"""Tests for the operator's look-up after a submit that dies (scripts/hardware_lookup.py, #125 amendment 41).

Every test runs against a fake service: nothing here reaches IBM. The plan and its criteria are in
``docs/implementations/2026-12-11-issue-125-dead-submit-lookup.md``.
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterable, Sequence
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import pytest
import scripts.hardware_lookup as hl
import scripts.hardware_submit as hs
from qiskit_ibm_runtime.exceptions import RuntimeInvalidStateError

from superconducted.calibration.poller import DEFAULT_CHANNEL

FAKE_TOKEN = "fake-token-for-the-lookup-tests-0123456789"
DAY = "2026-12-18"
MAIN_TAG = "issue-125-job-03"
CHECK_TAG = "issue-125-t1-03"
CREATED = datetime(2026, 12, 18, 3, 46, 12, tzinfo=UTC)


# --- the fake service -------------------------------------------------------------------------


class FakeJob:
    """A runtime job as the look-up reads it: id, status, tags, creation date, metrics, cancel."""

    def __init__(
        self,
        job_id: str,
        statuses: Sequence[str],
        tags: Sequence[str] = (MAIN_TAG,),
        *,
        created: datetime | None = CREATED,
        usage: dict[str, Any] | None = None,
        cancel_error: Exception | None = None,
    ) -> None:
        self._id = job_id
        self._statuses = list(statuses)
        self.tags = list(tags)
        self.creation_date = created
        self._usage = usage
        self._cancel_error = cancel_error
        self.cancelled = False

    def job_id(self) -> str:
        return self._id

    def status(self) -> str:
        """Each read takes the next status in the list; the last one stays."""
        if self.cancelled:
            return "CANCELLED"
        if len(self._statuses) > 1:
            return self._statuses.pop(0)
        return self._statuses[0]

    def cancel(self) -> None:
        if self._cancel_error is not None:
            raise self._cancel_error
        self.cancelled = True

    def metrics(self) -> dict[str, Any]:
        return {} if self._usage is None else {"usage": dict(self._usage)}

    def result(self) -> Any:
        raise AssertionError("the look-up fetched a result")


class FakeService:
    """Returns the jobs it was given for any query, as the service would after its own filter."""

    def __init__(self, jobs: Iterable[FakeJob], **kwargs: Any) -> None:
        self.kwargs = kwargs
        self._jobs = list(jobs)
        self.queries: list[dict[str, Any]] = []

    def backend(self, name: str) -> object:
        assert name == hs.BACKEND
        return object()

    def jobs(self, **kwargs: Any) -> list[FakeJob]:
        self.queries.append(kwargs)
        return list(self._jobs)

    def job(self, job_id: str) -> FakeJob:
        return next(j for j in self._jobs if j.job_id() == job_id)


def _factory(*jobs: FakeJob) -> tuple[Callable[..., FakeService], list[FakeService]]:
    services: list[FakeService] = []

    def factory(**kwargs: Any) -> FakeService:
        service = FakeService(jobs, **kwargs)
        services.append(service)
        return service

    return factory, services


def _no_network(**kwargs: Any) -> Any:
    raise AssertionError("connected to the service")


# --- the day's folder, as the morning leaves it -----------------------------------------------


def _env(tmp_path: Path) -> Path:
    path = tmp_path / ".env"
    path.write_text(
        f"IBM_QUANTUM_TOKEN={FAKE_TOKEN}\nIBM_QUANTUM_INSTANCE=crn:fake\n", encoding="utf-8"
    )
    return path


def _options(tags: Sequence[str]) -> dict[str, Any]:
    if len(tags) == 1:
        return hs.pinned_options(tags[0])
    return {"environment": {"job_tags": list(tags)}}


def _day(
    tmp_path: Path,
    *,
    name: str = DAY,
    tags: Sequence[str] = (MAIN_TAG,),
    job_id: str | None = None,
    missed: bool = False,
    record: bool = True,
) -> Path:
    """A main job's folder: ``submission.json`` alone is a dead submit."""
    day = tmp_path / "jobs" / name
    day.mkdir(parents=True)
    if record:
        submission = {"job_number": 3, "backend": hs.BACKEND, "options": _options(tags)}
        (day / "submission.json").write_text(json.dumps(submission), encoding="utf-8")
    if job_id is not None:
        (day / "job_id.txt").write_text(job_id + "\n", encoding="utf-8")
    if missed:
        (day / "missed.json").write_text('{"missed": true}', encoding="utf-8")
    return day


def _check_day(
    tmp_path: Path,
    *,
    tags: Sequence[str] = (CHECK_TAG,),
    check_id: str | None = None,
    record: bool = True,
) -> Path:
    """A day whose main job has its id and whose ``T1`` check's submit died."""
    day = _day(tmp_path, job_id="main-job")
    if record:
        sealed = {"job_number": 3, "options": _options(tags)}
        (day / "t1-sealed.json").write_text(json.dumps(sealed), encoding="utf-8")
    if check_id is not None:
        (day / "t1-job_id.txt").write_text(check_id + "\n", encoding="utf-8")
    return day


def _run(
    day: Path,
    env: Path,
    factory: Callable[..., Any],
    *extra: str,
) -> int:
    return hl.main(["--day-dir", str(day), "--env-file", str(env), *extra], service_factory=factory)


def _snapshot(folder: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(folder)): p.read_bytes() for p in sorted(folder.rglob("*")) if p.is_file()
    }


# --- no second copy of the code ---------------------------------------------------------------


def test_the_lookup_uses_the_submit_scripts_own_names() -> None:
    assert hl.BACKEND is hs.BACKEND
    assert hl.WAITING is hs.WAITING
    assert hl.EXIT_REFUSED is hs.EXIT_REFUSED
    assert hl.RefusedError is hs.RefusedError
    assert hl.ibm_device is hs.ibm_device
    assert hl.submit_unconfirmed is hs.submit_unconfirmed
    assert hl.check_submit_unconfirmed is hs.check_submit_unconfirmed


def test_it_connects_with_the_same_arguments_as_the_morning(tmp_path: Path) -> None:
    env = _env(tmp_path)
    morning: list[dict[str, Any]] = []

    def capture(**kwargs: Any) -> FakeService:
        morning.append(kwargs)
        return FakeService([])

    hs.ibm_device(env, service_factory=capture)
    factory, services = _factory(FakeJob("job-a", ["DONE"]))

    assert _run(_day(tmp_path), env, factory) == 0
    assert services[0].kwargs == morning[0]
    assert services[0].kwargs == {
        "token": FAKE_TOKEN,
        "channel": DEFAULT_CHANNEL,
        "instance": "crn:fake",
    }


# --- the folder decides, before any network ---------------------------------------------------


def test_the_tag_comes_from_the_days_submission_record(tmp_path: Path) -> None:
    factory, services = _factory(FakeJob("job-a", ["DONE"]))
    assert _run(_day(tmp_path), _env(tmp_path), factory) == 0
    assert services[0].queries[0]["job_tags"] == [MAIN_TAG]


def test_a_t1_check_reads_its_tag_from_t1_sealed(tmp_path: Path) -> None:
    factory, services = _factory(FakeJob("check-a", ["DONE"], tags=[CHECK_TAG]))
    assert _run(_check_day(tmp_path), _env(tmp_path), factory, "--t1-check") == 0
    assert services[0].queries[0]["job_tags"] == [CHECK_TAG]


@pytest.mark.parametrize("t1_check", [False, True], ids=["main", "check"])
def test_a_folder_without_its_record_is_refused_before_connecting(
    tmp_path: Path, t1_check: bool, capsys: pytest.CaptureFixture[str]
) -> None:
    if t1_check:
        day = _check_day(tmp_path, record=False)
        extra: tuple[str, ...] = ("--t1-check",)
    else:
        day = _day(tmp_path, record=False)
        extra = ()
    assert _run(day, _env(tmp_path), _no_network, *extra) == hs.EXIT_REFUSED
    assert "refused" in capsys.readouterr().err


def test_a_folder_whose_name_is_not_a_date_is_refused_before_connecting(
    tmp_path: Path,
) -> None:
    day = _day(tmp_path, name="day-three")
    assert _run(day, _env(tmp_path), _no_network) == hs.EXIT_REFUSED


@pytest.mark.parametrize(
    "tags",
    [(), (MAIN_TAG, "issue-125-job-04"), ("another-project-03",), (CHECK_TAG,)],
    ids=["no tag", "two tags", "a foreign tag", "a check's tag on the main job"],
)
def test_a_record_whose_tags_are_not_one_of_ours_is_refused_before_connecting(
    tmp_path: Path, tags: tuple[str, ...]
) -> None:
    day = _day(tmp_path, tags=tags)
    assert _run(day, _env(tmp_path), _no_network) == hs.EXIT_REFUSED


def test_a_check_record_with_the_main_jobs_tag_is_refused_before_connecting(
    tmp_path: Path,
) -> None:
    day = _check_day(tmp_path, tags=(MAIN_TAG,))
    assert _run(day, _env(tmp_path), _no_network, "--t1-check") == hs.EXIT_REFUSED


def test_cancel_is_refused_on_a_day_whose_job_id_is_on_disk(tmp_path: Path) -> None:
    day = _day(tmp_path, job_id="job-a")
    assert _run(day, _env(tmp_path), _no_network, "--cancel-waiting") == hs.EXIT_REFUSED


def test_cancel_is_refused_on_a_day_recorded_missed(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    day = _day(tmp_path, missed=True)
    assert _run(day, _env(tmp_path), _no_network, "--cancel-waiting") == hs.EXIT_REFUSED
    assert "missed" in capsys.readouterr().err


def test_cancel_of_a_check_is_refused_when_its_id_is_on_disk(tmp_path: Path) -> None:
    day = _check_day(tmp_path, check_id="check-a")
    assert (
        _run(day, _env(tmp_path), _no_network, "--t1-check", "--cancel-waiting") == hs.EXIT_REFUSED
    )


def test_an_env_file_without_a_token_is_refused(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    env.write_text("IBM_QUANTUM_CHANNEL=x\n", encoding="utf-8")
    assert _run(_day(tmp_path), env, _no_network) == hs.EXIT_REFUSED


def test_listing_a_healthy_day_prints_the_id_on_disk_beside_the_list(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    factory, _ = _factory(FakeJob("job-a", ["DONE"]))
    assert _run(_day(tmp_path, job_id="job-a"), _env(tmp_path), factory) == 0
    out = capsys.readouterr().out
    assert "job_id.txt: job-a" in out
    assert "job job-a" in out


# --- what the service is asked ----------------------------------------------------------------


def test_the_service_is_asked_for_every_job_with_the_tag_on_ibm_fez_since_the_day_before(
    tmp_path: Path,
) -> None:
    factory, services = _factory(FakeJob("job-a", ["DONE"]))
    assert _run(_day(tmp_path), _env(tmp_path), factory) == 0
    assert services[0].queries == [
        {
            "job_tags": [MAIN_TAG],
            "backend_name": "ibm_fez",
            "created_after": datetime(2026, 12, 17, 0, 0, tzinfo=UTC),
            "limit": None,
        }
    ]


def test_a_returned_job_without_the_tag_is_refused_and_nothing_is_cancelled(
    tmp_path: Path,
) -> None:
    stray = FakeJob("job-x", ["QUEUED"], tags=["issue-125-job-04"])
    factory, _ = _factory(stray)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hs.EXIT_REFUSED
    assert not stray.cancelled


def test_a_returned_job_with_no_tags_is_refused_and_nothing_is_cancelled(tmp_path: Path) -> None:
    """The library builds a job's tags from the response's ``tags``, which may be absent (None)."""
    bare = FakeJob("job-x", ["QUEUED"])
    bare.tags = None  # type: ignore[assignment]
    factory, _ = _factory(bare)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hs.EXIT_REFUSED
    assert not bare.cancelled


# --- what is cancelled and what is left -------------------------------------------------------


@pytest.mark.parametrize("status", ["INITIALIZING", "QUEUED", "VALIDATING"])
def test_a_waiting_job_is_cancelled(
    tmp_path: Path, status: str, capsys: pytest.CaptureFixture[str]
) -> None:
    job = FakeJob("job-a", [status])
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == 0
    assert job.cancelled
    out = capsys.readouterr().out
    assert "cancelled job-a" in out
    assert "status now CANCELLED" in out


@pytest.mark.parametrize("status", ["RUNNING", "DONE", "ERROR", "CANCELLED"])
def test_a_job_that_is_not_waiting_is_left(
    tmp_path: Path, status: str, capsys: pytest.CaptureFixture[str]
) -> None:
    job = FakeJob("job-a", [status])
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == 0
    assert not job.cancelled
    assert f"left job-a as it is: {status}" in capsys.readouterr().out


def test_without_cancel_waiting_a_queued_job_is_only_listed(tmp_path: Path) -> None:
    job = FakeJob("job-a", ["QUEUED"])
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory) == 0
    assert not job.cancelled


def test_the_status_is_read_again_before_the_cancel(tmp_path: Path) -> None:
    job = FakeJob("job-a", ["QUEUED", "RUNNING"])
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == 0
    assert not job.cancelled


def test_a_cancel_the_service_refuses_exits_2(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = FakeJob(
        "job-a", ["QUEUED"], cancel_error=RuntimeInvalidStateError("Job cannot be cancelled: 409")
    )
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hs.EXIT_REFUSED
    assert "Job cannot be cancelled" in capsys.readouterr().err


def test_a_check_whose_submit_died_is_cancelled_while_waiting(tmp_path: Path) -> None:
    job = FakeJob("check-a", ["QUEUED"], tags=[CHECK_TAG])
    factory, _ = _factory(job)
    day = _check_day(tmp_path)
    assert _run(day, _env(tmp_path), factory, "--t1-check", "--cancel-waiting") == 0
    assert job.cancelled


# --- none found, and more than one ------------------------------------------------------------


def test_none_found_exits_4_and_says_it_is_not_proof(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    factory, _ = _factory()
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hl.EXIT_NONE_FOUND
    assert hl.EXIT_NONE_FOUND == 4
    assert "not proof" in capsys.readouterr().out


def test_more_than_one_job_settles_each_and_exits_5(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """The lead's answer 2 (2026-12-11): amendment 41 for each job carrying the tag."""
    first = FakeJob("job-a", ["QUEUED"])
    second = FakeJob("job-b", ["DONE"])
    third = FakeJob("job-c", ["VALIDATING"])
    factory, _ = _factory(first, second, third)
    assert (
        _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hl.EXIT_MORE_THAN_ONE
    )
    assert hl.EXIT_MORE_THAN_ONE == 5
    assert first.cancelled
    assert not second.cancelled
    assert third.cancelled
    out = capsys.readouterr().out
    assert "3 jobs carry" in out
    assert "cancelled job-a" in out
    assert "left job-b as it is: DONE" in out
    assert "cancelled job-c" in out


def test_more_than_one_job_is_only_listed_without_cancel_waiting(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = FakeJob("job-a", ["QUEUED"])
    second = FakeJob("job-b", ["QUEUED"])
    factory, _ = _factory(first, second)
    assert _run(_day(tmp_path), _env(tmp_path), factory) == hl.EXIT_MORE_THAN_ONE
    assert not first.cancelled
    assert not second.cancelled
    out = capsys.readouterr().out
    assert "job job-a" in out
    assert "job job-b" in out
    assert "2 jobs carry" in out


def test_a_refusal_among_several_jobs_does_not_stop_the_next_cancel(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    first = FakeJob(
        "job-a", ["QUEUED"], cancel_error=RuntimeInvalidStateError("Job cannot be cancelled: 409")
    )
    second = FakeJob("job-b", ["QUEUED"])
    factory, _ = _factory(first, second)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hs.EXIT_REFUSED
    assert second.cancelled
    captured = capsys.readouterr()
    assert "2 jobs carry" in captured.out
    assert "cancelled job-b" in captured.out
    assert "job-a" in captured.err
    assert "Job cannot be cancelled" in captured.err


def test_with_several_jobs_each_status_is_read_again_before_its_cancel(tmp_path: Path) -> None:
    first = FakeJob("job-a", ["QUEUED", "RUNNING"])
    second = FakeJob("job-b", ["QUEUED"])
    factory, _ = _factory(first, second)
    assert (
        _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == hl.EXIT_MORE_THAN_ONE
    )
    assert not first.cancelled
    assert second.cancelled


def test_more_than_one_job_says_to_post_the_output_on_125(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    factory, _ = _factory(FakeJob("job-a", ["DONE"]), FakeJob("job-b", ["DONE"]))
    assert _run(_day(tmp_path), _env(tmp_path), factory) == hl.EXIT_MORE_THAN_ONE
    assert "post this output on #125" in capsys.readouterr().out


# --- what is printed, and what is not ---------------------------------------------------------


def test_each_job_is_printed_with_its_status_creation_time_in_utc_and_usage_entry(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    istanbul = timezone(timedelta(hours=3))
    job = FakeJob(
        "job-a",
        ["DONE"],
        created=datetime(2026, 12, 18, 6, 46, 12, tzinfo=istanbul),
        usage={"quantum_seconds": 31, "qpu_charge_time_seconds": 33},
    )
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory) == 0
    out = capsys.readouterr().out
    assert "job job-a" in out
    assert "status DONE" in out
    assert "created 2026-12-18T03:46:12+00:00" in out
    assert MAIN_TAG in out
    assert '"quantum_seconds": 31' in out
    assert '"qpu_charge_time_seconds": 33' in out


def test_the_token_is_in_no_output_and_no_result_is_fetched(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    job = FakeJob("job-a", ["QUEUED"], usage={"quantum_seconds": 2})
    factory, _ = _factory(job)
    assert _run(_day(tmp_path), _env(tmp_path), factory, "--cancel-waiting") == 0
    captured = capsys.readouterr()
    assert FAKE_TOKEN not in captured.out + captured.err


def test_nothing_is_written_into_the_jobs_folder(tmp_path: Path) -> None:
    day = _day(tmp_path)
    jobs = day.parent
    before = _snapshot(jobs)
    job = FakeJob("job-a", ["QUEUED"])
    factory, _ = _factory(job)
    assert _run(day, _env(tmp_path), factory, "--cancel-waiting") == 0
    assert job.cancelled
    assert _snapshot(jobs) == before
