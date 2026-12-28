import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from options_plus_watchdog import (Decider, Observation, disable_logging, last_log_time, marker_seen,
                                   pending_press, worst_delay)

T0 = datetime(2026, 12, 18, 20, 0, 0)
HEALTHY = Observation(service_running=True, updating=False, agent_running=True)
AGENT_GONE = Observation(service_running=True, updating=False, agent_running=False)
PROBE_FAILED = Observation(service_running=True, updating=False, agent_running=True, probe_ok=False)
PROBE_PASSED = Observation(service_running=True, updating=False, agent_running=True, probe_ok=True)


def minutes(n):
    return T0 + timedelta(minutes=n)


class DeciderTests(unittest.TestCase):
    def test_healthy_agent_is_left_alone(self):
        decider = Decider()
        self.assertIsNone(decider.decide(HEALTHY, minutes(0)))
        self.assertIsNone(decider.decide(PROBE_PASSED, minutes(1)))

    def test_agent_gone_once_is_given_time_to_come_back(self):
        self.assertIsNone(Decider().decide(AGENT_GONE, minutes(0)))

    def test_agent_gone_twice_running_is_restarted(self):
        decider = Decider()
        decider.decide(AGENT_GONE, minutes(0))
        self.assertIn("not running", decider.decide(AGENT_GONE, minutes(1)))

    def test_agent_back_between_checks_resets_the_count(self):
        decider = Decider()
        decider.decide(AGENT_GONE, minutes(0))
        decider.decide(HEALTHY, minutes(1))
        self.assertIsNone(decider.decide(AGENT_GONE, minutes(2)))

    def test_one_failed_probe_is_not_enough(self):
        self.assertIsNone(Decider().decide(PROBE_FAILED, minutes(0)))

    def test_two_failed_probes_in_a_row_restart(self):
        decider = Decider()
        decider.decide(PROBE_FAILED, minutes(0))
        self.assertIn("probe", decider.decide(PROBE_FAILED, minutes(1)))

    def test_a_passed_probe_resets_the_failures(self):
        decider = Decider()
        decider.decide(PROBE_FAILED, minutes(0))
        decider.decide(PROBE_PASSED, minutes(1))
        self.assertIsNone(decider.decide(PROBE_FAILED, minutes(2)))

    def test_a_check_without_probe_keeps_the_failures(self):
        decider = Decider()
        decider.decide(PROBE_FAILED, minutes(0))
        decider.decide(HEALTHY, minutes(1))
        self.assertIsNotNone(decider.decide(PROBE_FAILED, minutes(2)))

    def test_stopped_service_means_options_plus_was_stopped_on_purpose(self):
        decider = Decider()
        stopped = Observation(service_running=False, updating=False, agent_running=False)
        for minute in range(5):
            self.assertIsNone(decider.decide(stopped, minutes(minute)))

    def test_nothing_is_restarted_during_an_update(self):
        decider = Decider()
        updating = Observation(service_running=True, updating=True, agent_running=False)
        for minute in range(5):
            self.assertIsNone(decider.decide(updating, minutes(minute)))

    def test_restarts_are_spaced_out(self):
        decider = Decider(min_restart_gap=timedelta(minutes=10))
        decider.decide(AGENT_GONE, minutes(0))
        self.assertIsNotNone(decider.decide(AGENT_GONE, minutes(1)))
        decider.decide(AGENT_GONE, minutes(2))
        self.assertIsNone(decider.decide(AGENT_GONE, minutes(3)))
        self.assertIsNotNone(decider.decide(AGENT_GONE, minutes(11)))


LOG = """[2026-12-18] [20:03:58.477] [ControllerImplLogger:44608] [debug] [process_watcher.cpp:23] [0 ms] Process watcher: ref_count returns to 1. Firing application event: type: APPLICATION_START
application {
  name: "PING.EXE"
  process_id: 38400
  session_id: 1
}
time: "20261218T190358.974993"

[2026-12-18] [20:04:00.587] [ControllerImplLogger:30248] [error] [profiles_v2_endpoint_impl.cpp:4093] [0 ms] There are pending tasks.
"""

FIRED_AT = datetime(2026, 12, 28, 17, 11, 15, tzinfo=timezone.utc)


def fired(source, at, happened):
    """An event as the agent logs it: the line in local time, the event's own stamp in UTC."""
    return (f"[{at.astimezone():%Y-%m-%d}] [{at.astimezone():%H:%M:%S}.469] [ControllerImplLogger:38176] [debug] [{source}] "
            "[0 ms] Process watcher: ref_count returns to 1. Firing application event: type: APPLICATION_START\n"
            'application {\n  name: "bash.exe"\n  process_id: 38664\n}\n'
            f'time: "{happened:%Y%m%dT%H%M%S}.276664"\n\n')


OTHER_JOB = ("[2026-12-28] [16:57:38.488] [ControllerImplLogger:2956] [info] [router_impl.cpp:563] [0 ms]"
             "   Pending: [1400166 - BROADCAST /applications/event/raw]\n")
WAITING = ("[2026-12-28] [18:10:40.615] [ControllerImplLogger:18256] [info] [router_impl.cpp:563] [0 ms]"
           "   Pending: [{job} - SET /v2/trigger/event]\n")


class LogTests(unittest.TestCase):
    def test_marker_found_by_its_process_id(self):
        self.assertTrue(marker_seen(LOG, 38400))

    def test_other_process_ids_do_not_count(self):
        self.assertFalse(marker_seen(LOG, 3840))
        self.assertFalse(marker_seen(LOG, 384001))

    def test_events_fired_as_they_happen_have_no_delay(self):
        self.assertEqual(worst_delay(fired("process_watcher_win.cpp:748", FIRED_AT, FIRED_AT)), timedelta(0))

    def test_the_worst_delay_counts_among_events_fired_on_time(self):
        late = fired("process_watcher.cpp:23", FIRED_AT, FIRED_AT - timedelta(seconds=642))
        on_time = fired("process_watcher_win.cpp:748", FIRED_AT, FIRED_AT)
        self.assertEqual(worst_delay(on_time + late + on_time), timedelta(seconds=642))

    def test_a_log_without_events_has_no_delay(self):
        self.assertEqual(worst_delay(WAITING.format(job=17)), timedelta(0))

    def test_pending_press_is_the_last_one_waiting(self):
        self.assertEqual(pending_press(WAITING.format(job=17) + WAITING.format(job=1610523)), 1610523)

    def test_other_pending_jobs_are_not_presses(self):
        self.assertIsNone(pending_press(OTHER_JOB))

    def test_last_log_time_is_the_last_lines_local_time(self):
        self.assertEqual(last_log_time(LOG), datetime(2026, 12, 18, 20, 4, 0, 587000))

    def test_last_log_time_of_text_without_lines_is_none(self):
        self.assertIsNone(last_log_time('  process_id: 1\n'))


class DisableLoggingTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.desktop = Path(folder.name)
        self.old = self.desktop / "LogiOptionsPlus-20261219T141823-logs.zip.log"
        self.old.write_text("asked for by hand")
        self.new = self.desktop / "LogiOptionsPlus-20261228T080935-logs.zip.log"

    def test_the_export_it_causes_is_removed_and_nothing_else(self):
        other = self.desktop / "notes.log"

        def agent(flag):
            self.assertEqual(flag, "--disable_logging")
            self.new.write_text("export")
            other.write_text("unrelated")

        disable_logging(self.desktop, agent)

        self.assertEqual(sorted(self.desktop.iterdir()), sorted([self.old, other]))

    def test_an_export_that_lands_after_the_command_returns_is_removed(self):
        late = threading.Timer(0.3, self.new.write_text, ["export"])
        disable_logging(self.desktop, lambda flag: late.start())
        late.join()

        self.assertEqual(list(self.desktop.iterdir()), [self.old])

    def test_the_export_is_removed_even_if_the_command_fails(self):
        def agent(flag):
            self.new.write_text("half an export")
            raise OSError("boom")

        with self.assertRaises(OSError):
            disable_logging(self.desktop, agent)

        self.assertEqual(list(self.desktop.iterdir()), [self.old])


if __name__ == "__main__":
    unittest.main()
