package org.batchconv.bridge;

public final class JobNoticeTest {
    private static JobNotice work(JobNotice prior, String id, int value, boolean english) {
        return new JobNotice(prior, id, "encoder", "processing", value,
                true, false, true, english, english);
    }

    public static void main(String[] args) {
        JobNotice notice = work(null, "a", 35, false);
        assert notice.title().equals("Энкодер · 35%");
        assert notice.label("pause").equals("Пауза");
        assert notice.command(null) == null;
        assert notice.command("cancel") == null;
        assert notice.command(notice.action("resume")) == null;
        assert notice.command(notice.action("pause")).equals("pause");
        assert work(notice, "a", 35, false).sameDisplay(notice);
        assert !work(notice, "a", 35, true).sameDisplay(notice);
        JobNotice tick = work(notice, "a", 40, true);
        assert !tick.sameDisplay(notice);
        assert tick.title().equals("Encoder · 40%");
        assert tick.command(notice.action("pause")).equals("pause");
        JobNotice paused = new JobNotice(tick, "a", "encoder", "paused", 40,
                false, true, true, false, false);
        assert paused.label("resume").equals("Пуск");
        assert paused.detail().equals("На паузе");
        assert paused.command(paused.action("pause")) == null;
        assert paused.command(paused.action("resume")).equals("resume");
        assert paused.command(tick.action("cancel")) == null;
        assert work(paused, "a", 41, false).command(tick.action("pause")) == null;
        assert work(notice, "b", 35, false).command(notice.action("cancel")) == null;
        JobNotice next = new JobNotice(paused, "b", "converter", "queued", -1,
                false, false, true, true, false);
        assert next.title().equals("Converter") && next.percent == -1;
        assert next.detail().equals("Waiting in queue");
        assert next.label("cancel").equals("Cancel");
        assert next.command(next.action("cancel")).equals("cancel");
        JobNotice stopping = new JobNotice(next, "b", "converter", "cancelling", 101,
                false, false, false, false, false);
        assert stopping.title().equals("Конвертер · 100%");
        assert stopping.command(stopping.action("cancel")) == null;
        assert stopping.command(next.action("cancel")) == null;
        System.out.println("PASS JVM: notification language, progress, allowed actions and stale commands");
    }
}
