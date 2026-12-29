package org.batchconv.bridge;

import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.List;

import org.batchconv.bridge.DocumentTransfers.Outcome;
import org.batchconv.bridge.DocumentTransfers.Request;
import org.batchconv.bridge.DocumentTransfers.SaveQueue;

/** Plain JVM regression tests. No Android device, storage provider or network required. */
public final class DocumentTransfersTest {
    interface Operation {
        void run() throws Exception;
    }

    static void mustFail(Operation action) throws Exception {
        try {
            action.run();
            throw new AssertionError("Expected an I/O error");
        } catch (IOException expected) {
            // A failed transfer must never be reported as saved.
        }
    }

    static final long LIMIT = 524288000L;

    static long copy(long bytes, long expected, boolean space) throws Exception {
        // Generate lengths without allocating a 500 MiB array or writing real files.
        InputStream source = new InputStream() {
            long remaining = bytes;
            public int read() { throw new AssertionError("Use bounded buffers"); }
            public int read(byte[] buffer, int start, int length) {
                if (remaining == 0) return -1;
                int count = (int) Math.min(length, remaining);
                remaining -= count;
                return count;
            }
        };
        OutputStream sink = new OutputStream() {
            public void write(int value) { throw new AssertionError("Use bounded buffers"); }
            public void write(byte[] buffer, int offset, int length) { assert length <= 65536; }
        };
        return DocumentTransfers.copy(source, sink, expected, LIMIT, n -> space);
    }

    static void imports() throws Exception {
        assert copy(5, -1, true) == 5;
        assert copy(LIMIT, LIMIT, true) == LIMIT;
        mustFail(() -> copy(LIMIT + 1, -1, true));
        mustFail(() -> copy(0, -1, true));
        mustFail(() -> copy(9, 10, true));
        mustFail(() -> copy(11, 10, true));
        mustFail(() -> copy(10, -1, false));
        byte[] original = new byte[65537];
        original[65536] = 5;
        ByteArrayOutputStream dest = new ByteArrayOutputStream();
        assert DocumentTransfers.copy(new ByteArrayInputStream(original), dest, -1, original.length,
                n -> true) == original.length;
        assert Arrays.equals(dest.toByteArray(), original);
        InputStream broken = new InputStream() {
            public int read() throws IOException { throw new IOException("provider disconnected"); }
        };
        mustFail(() -> DocumentTransfers.copy(broken, dest, -1, LIMIT, n -> true));
        mustFail(() -> DocumentTransfers.copy(new ByteArrayInputStream(original), dest, -1, 65536, n -> true));
    }

    static void exports() throws Exception {
        SaveQueue queue = new SaveQueue();
        List<Outcome> events = new ArrayList<>();
        Request first = new Request("report.json", "application/json", out -> {
            out.write(1);
            return 1;
        }, events::add);
        Request second = new Request("result.mp4", "video/mp4", out -> {
            out.write(2);
            return 1;
        }, events::add);
        queue.add(first);
        queue.add(second);
        assert queue.next() == first;
        assert queue.accept(second.code) == null;
        assert queue.accept(first.code) == first;
        assert queue.accept(first.code) == null;
        assert queue.next() == null;
        mustFail(() -> first.writeAndClose(new ByteArrayOutputStream() {
            public void close() throws IOException {
                assert queue.next() == null;
                assert events.isEmpty();
                throw new IOException("provider rejected close");
            }
        }));
        mustFail(() -> first.writeAndClose(null));
        queue.finish(first, Outcome.FAILED);
        assert queue.next() == second;
        queue.finish(first, Outcome.SAVED);
        assert queue.accept(first.code) == null;
        assert queue.accept(second.code) == second;
        ByteArrayOutputStream dest = new ByteArrayOutputStream();
        assert second.filename.equals("result.mp4") && second.mime.equals("video/mp4");
        assert second.writeAndClose(dest) == 1 && dest.toByteArray()[0] == 2;
        queue.finish(second, Outcome.SAVED);
        assert queue.next() == null;
        queue.add(first);
        assert queue.next() == first;
        queue.finish(first, Outcome.CANCELLED);
        queue.add(second);
        assert queue.next() == second;
        queue.clear();
        queue.finish(second, Outcome.SAVED);
        assert queue.next() == null && queue.accept(second.code) == null;
        assert events.equals(Arrays.asList(Outcome.FAILED, Outcome.SAVED, Outcome.CANCELLED));
    }

    public static void main(String[] args) throws Exception {
        if (!DocumentTransfersTest.class.desiredAssertionStatus()) throw new AssertionError("Use java -ea");
        imports();
        exports();
        System.out.println("PASS JVM: import bounds, EOF, byte integrity, queue, cancellation, failed close");
    }
}
