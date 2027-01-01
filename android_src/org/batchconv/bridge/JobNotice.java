package org.batchconv.bridge;

import java.util.UUID;

/** Immutable view of a single worker. No filenames, tokens or error messages. */
final class JobNotice {
    final String job, module, status, generation;
    final int percent;
    final boolean pause, resume, cancel, english, light;

    JobNotice(JobNotice old, String job, String module, String status, int percent,
              boolean pause, boolean resume, boolean cancel, boolean english, boolean light) {
        this.job = job;
        this.module = module;
        this.status = status;
        this.percent = Math.min(100, Math.max(-1, percent));
        this.pause = pause;
        this.resume = resume;
        this.cancel = cancel;
        this.english = english;
        this.light = light;
        // Keep buttons valid across progress ticks, invalidate them on any transition.
        generation = old != null && job.equals(old.job) && status.equals(old.status)
                && pause == old.pause && resume == old.resume && cancel == old.cancel
                ? old.generation : UUID.randomUUID().toString();
    }

    boolean sameDisplay(JobNotice old) {
        return old != null && generation.equals(old.generation) && percent == old.percent
                && english == old.english && light == old.light && module.equals(old.module);
    }

    String action(String name) {
        return generation + "." + name;
    }

    String command(String action) {
        if (pause && action("pause").equals(action)) return "pause";
        if (resume && action("resume").equals(action)) return "resume";
        if (cancel && action("cancel").equals(action)) return "cancel";
        return null;
    }

    String title() {
        String function;
        if ("encoder".equals(module)) function = english ? "Encoder" : "Энкодер";
        else if ("converter".equals(module)) function = english ? "Converter" : "Конвертер";
        else function = "BatchConv";
        return percent < 0 ? function : function + " · " + percent + "%";
    }

    String detail() {
        switch (status) {
            case "paused": return english ? "Paused" : "На паузе";
            case "queued": return english ? "Waiting in queue" : "В очереди";
            case "cancelling": return english ? "Cancelling…" : "Отмена…";
            default: return english ? "Processing file" : "Обработка файла";
        }
    }

    String label(String command) {
        switch (command) {
            case "pause": return english ? "Pause" : "Пауза";
            case "resume": return english ? "Resume" : "Пуск";
            case "cancel": return english ? "Cancel" : "Отмена";
            default: throw new IllegalArgumentException("Unknown command");
        }
    }
}
