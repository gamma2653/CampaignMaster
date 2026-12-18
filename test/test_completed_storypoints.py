"""Tests for the plan-side view of completed story points (executing.completed_storypoints)."""

from campaign_master.content import executing, planning

COMPLETED = executing.ExecutionStatus.COMPLETED


def _id(prefix: str, numeric: int) -> planning.ID:
    return planning.ID(prefix=prefix, numeric=numeric)


def _plan(**overrides) -> planning.CampaignPlan:
    data = dict(
        obj_id=_id("CampPlan", 1),
        title="Curse",
        storypoints=[
            planning.Point(obj_id=_id("P", 1), name="The Ambush"),
            planning.Point(obj_id=_id("P", 2), name="The Mill"),
            planning.Point(obj_id=_id("P", 3), description="Lift the curse\nAt midnight"),
        ],
    )
    data.update(overrides)
    return planning.CampaignPlan(**data)


def _entry(numeric: int, status=COMPLETED, raw: str = "", refined: str = "", prefix: str = "P"):
    return executing.ExecutionEntry(
        entity_id=_id(prefix, numeric),
        entity_type="Point",
        status=status,
        raw_notes=raw,
        refined_notes=refined,
    )


def _session(numeric: int, entries, date: str = "", title: str = "", plan_numeric: int = 1):
    return executing.CampaignExecution(
        obj_id=_id("EX", numeric),
        campaign_plan_id=_id("CampPlan", plan_numeric),
        title=title,
        session_date=date,
        entries=entries,
    )


class TestCompletedStorypoints:
    def test_lists_completed_points_in_plan_order(self):
        sessions = [
            _session(1, [_entry(3), _entry(1)], date="2026-01-10", title="Session One"),
        ]
        completed = executing.completed_storypoints(_plan(), sessions)

        assert [point.point_id for point in completed] == [_id("P", 1), _id("P", 3)]
        assert [point.name for point in completed] == ["The Ambush", "Lift the curse"]

    def test_session_details(self):
        sessions = [_session(4, [_entry(1, raw="They fought")], date="2026-01-10", title="Session One")]
        [point] = executing.completed_storypoints(_plan(), sessions)

        assert point.completions == [
            executing.StorypointCompletion(
                execution_id=_id("EX", 4),
                title="Session One",
                session_date="2026-01-10",
                notes="They fought",
            )
        ]

    def test_refined_notes_preferred_over_raw(self):
        sessions = [_session(1, [_entry(1, raw="raw", refined="  The party won.  ")])]
        [point] = executing.completed_storypoints(_plan(), sessions)
        assert point.completions[0].notes == "The party won."

    def test_other_statuses_are_not_completed(self):
        sessions = [
            _session(
                1,
                [
                    _entry(1, status=executing.ExecutionStatus.IN_PROGRESS),
                    _entry(2, status=executing.ExecutionStatus.SKIPPED),
                    _entry(3, status=executing.ExecutionStatus.NOT_ENCOUNTERED),
                ],
            )
        ]
        assert executing.completed_storypoints(_plan(), sessions) == []

    def test_sessions_of_other_plans_are_ignored(self):
        sessions = [_session(1, [_entry(1)], plan_numeric=2), _session(2, [_entry(2)], plan_numeric=0)]
        assert executing.completed_storypoints(_plan(), sessions) == []

    def test_points_no_longer_in_the_plan_are_ignored(self):
        sessions = [_session(1, [_entry(99), _entry(1, prefix="C")])]
        assert executing.completed_storypoints(_plan(), sessions) == []

    def test_completed_once_stays_completed(self):
        sessions = [
            _session(1, [_entry(1)], date="2026-01-10"),
            _session(2, [_entry(1, status=executing.ExecutionStatus.IN_PROGRESS)], date="2026-01-17"),
        ]
        [point] = executing.completed_storypoints(_plan(), sessions)
        assert [c.execution_id for c in point.completions] == [_id("EX", 1)]

    def test_sessions_earliest_first_undated_last(self):
        sessions = [
            _session(1, [_entry(1)], date=""),
            _session(2, [_entry(1)], date="2026-02-01"),
            _session(3, [_entry(1)], date="2026-01-05"),
            _session(5, [_entry(1)], date="2026-02-01"),
            _session(4, [_entry(1)], date="2026-02-01"),
        ]
        [point] = executing.completed_storypoints(_plan(), sessions)
        assert [c.execution_id.numeric for c in point.completions] == [3, 2, 4, 5, 1]

    def test_blank_title_or_date_counts_as_none(self):
        sessions = [
            _session(1, [_entry(1)], date="  ", title="  "),
            _session(2, [_entry(1)], date=" 2026-01-10 ", title=" Session Two "),
        ]
        [point] = executing.completed_storypoints(_plan(), sessions)
        assert [(c.title, c.session_date) for c in point.completions] == [("Session Two", "2026-01-10"), ("", "")]

    def test_point_listed_twice_in_a_session_counts_once(self):
        sessions = [_session(1, [_entry(1, raw="first"), _entry(1, raw="second")])]
        [point] = executing.completed_storypoints(_plan(), sessions)
        assert [c.notes for c in point.completions] == ["first"]

    def test_unnamed_point(self):
        plan = _plan(storypoints=[planning.Point(obj_id=_id("P", 7))])
        [point] = executing.completed_storypoints(plan, [_session(1, [_entry(7)])])
        assert point.name == ""

    def test_plan_without_story_points(self):
        plan = _plan(storypoints=[])
        assert executing.completed_storypoints(plan, [_session(1, [_entry(1)])]) == []

    def test_no_sessions(self):
        assert executing.completed_storypoints(_plan(), []) == []
