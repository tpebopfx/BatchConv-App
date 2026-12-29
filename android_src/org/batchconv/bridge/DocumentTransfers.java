package org.batchconv.bridge;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.util.ArrayDeque;
import java.util.concurrent.atomic.AtomicInteger;

/** Stream and queue invariants shared by SAF, MediaStore and the plain JVM tests. */
final class DocumentTransfers {
    private DocumentTransfers() {}

    interface SpaceCheck {
        boolean available(int nextBytes);
    }

    /** A provider may omit SIZE. Always enforce the byte limit on the stream itself. */
    static long copy(InputStream input, OutputStream output, long expected, long limit,
                     SpaceCheck space) throws IOException {
        if (input == null || output == null) throw new IOException("Missing stream");
        long total = 0;
        byte[] buffer = new byte[64 * 1024];
        int read;
        while ((read = input.read(buffer)) != -1) {
            if (read == 0 || read > limit - total || !space.available(read)) {
                throw new IOException("Read stalled or storage limit reached");
            }
            output.write(buffer, 0, read);
            total += read;
        }
        if (total == 0 || (expected >= 0 && expected != total)) {
            throw new IOException("Incomplete transfer");
        }
        output.flush();
        return total;
    }

    interface Writer {
        long write(OutputStream output) throws Exception;
    }

    enum Outcome { SAVED, CANCELLED, FAILED }

    interface Completion {
        void complete(Outcome outcome);
    }

    // Android request codes are 16-bit. Share one sequence across pickers and Activity instances.
    private static final AtomicInteger SEQUENCE = new AtomicInteger();

    static int nextCode() {
        return 0x8000 + (SEQUENCE.getAndIncrement() & 0x3fff);
    }

    static final class Request {
        final int code = nextCode();
        final String filename;
        final String mime;
        private final Writer writer;
        private final Completion completion;

        Request(String filename, String mime, Writer writer, Completion completion) {
            this.filename = filename;
            this.mime = mime;
            this.writer = writer;
            this.completion = completion;
        }

        long writeAndClose(OutputStream stream) throws Exception {
            if (stream == null) throw new IOException("Missing destination");
            try (OutputStream output = stream) {
                long bytes = writer.write(output);
                if (bytes <= 0) throw new IOException("Empty export");
                output.flush();
                return bytes; // close() must succeed before the caller sees this result.
            }
        }
    }

    /** All transitions run on the UI thread. The worker only receives its immutable request. */
    static final class SaveQueue {
        private final ArrayDeque<Request> pending = new ArrayDeque<>();
        private Request active;
        private boolean writing;

        void add(Request request) {
            pending.add(request);
        }

        Request next() {
            if (active != null) return null;
            active = pending.poll();
            return active;
        }

        Request accept(int code) {
            if (active == null || active.code != code || writing) return null;
            writing = true;
            return active;
        }

        void finish(Request request, Outcome outcome) {
            if (request != active) return;
            active = null;
            writing = false;
            request.completion.complete(outcome);
        }

        void clear() {
            active = null;
            writing = false;
            pending.clear();
        }
    }
}
