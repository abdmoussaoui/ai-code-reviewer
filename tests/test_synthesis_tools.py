from src.models import CodeIssue
from src.tools.synthesis_tools import collect_issues
from src.tools.synthesis_tools import (
    deduplicate_issues
)
from src.tools.synthesis_tools import (
    group_issues_by_category,
    prioritize_issues,
    compute_statistics
)

def make_issue(
    agent,
    category,
    rule_id,
    severity="high"
):

    return CodeIssue(
        agent=agent,
        category=category,
        severity=severity,
        file="example.py",
        line=1,
        title="Test issue",
        evidence="Test evidence",
        recommendation="Test recommendation",
        rule_id=rule_id,
        confidence="probable"
    )


def test_collect_all_issues():

    state = {
        "dependency_issues": [
            make_issue(
                "dependencies",
                "architecture",
                "DEP001"
            )
        ],
        "quality_issues": [
            make_issue(
                "technical_debt",
                "quality",
                "QUAL001"
            )
        ],
        "security_issues": [
            make_issue(
                "security",
                "security",
                "SEC001"
            )
        ]
    }

    result = collect_issues(state)

    assert len(result) == 3

    assert [issue.rule_id for issue in result] == [
        "DEP001",
        "QUAL001",
        "SEC001"
    ]


def test_collect_empty_state():

    assert collect_issues({}) == []


def test_collect_partial_state():

    state = {
        "security_issues": [
            make_issue(
                "security",
                "security",
                "SEC001"
            )
        ]
    }

    result = collect_issues(state)

    assert len(result) == 1
    assert result[0].rule_id == "SEC001"


def test_collect_does_not_modify_state():

    original = [
        make_issue(
            "dependencies",
            "architecture",
            "DEP001"
        )
    ]

    state = {
        "dependency_issues": original
    }

    result = collect_issues(state)

    result.clear()

    assert len(original) == 1
    assert len(state["dependency_issues"]) == 1

def test_remove_duplicate_issues():

    issue = make_issue(
        "security",
        "security",
        "SEC001"
    )

    result = deduplicate_issues([
        issue,
        issue.model_copy()
    ])

    assert len(result) == 1


def test_keep_highest_severity():

    low = make_issue(
        "security",
        "security",
        "SEC001",
        severity="low"
    )

    high = low.model_copy(
        update={"severity": "high"}
    )

    result = deduplicate_issues([low, high])

    assert len(result) == 1
    assert result[0].severity == "high"


def test_keep_highest_confidence():

    probable = make_issue(
        "security",
        "security",
        "SEC001"
    )

    confirmed = probable.model_copy(
        update={"confidence": "confirmed"}
    )

    result = deduplicate_issues([
        probable,
        confirmed
    ])

    assert len(result) == 1
    assert result[0].confidence == "confirmed"


def test_keep_different_rules():

    issue1 = make_issue(
        "dependencies",
        "architecture",
        "DEP001"
    )

    issue2 = make_issue(
        "dependencies",
        "architecture",
        "ARCH001"
    )

    result = deduplicate_issues([
        issue1,
        issue2
    ])

    assert len(result) == 2


def test_deduplicate_empty_list():

    assert deduplicate_issues([]) == []

def test_group_issues_by_category():

    issues = [
        make_issue(
            "dependencies",
            "architecture",
            "DEP001"
        ),
        make_issue(
            "technical_debt",
            "quality",
            "QUAL001"
        ),
        make_issue(
            "security",
            "security",
            "SEC001"
        )
    ]

    groups = group_issues_by_category(issues)

    assert len(groups["architecture"]) == 1
    assert len(groups["quality"]) == 1
    assert len(groups["security"]) == 1


def test_prioritize_by_severity():

    low = make_issue(
        "technical_debt",
        "quality",
        "F401",
        severity="low"
    )

    high = make_issue(
        "security",
        "security",
        "SEC001",
        severity="high"
    )

    medium = make_issue(
        "technical_debt",
        "quality",
        "QUAL001",
        severity="medium"
    )

    result = prioritize_issues(
        [low, high, medium]
    )

    assert [i.severity for i in result] == [
        "high", "medium", "low"
    ]


def test_prioritize_by_confidence():

    probable = make_issue(
        "security",
        "security",
        "SEC001"
    )

    confirmed = probable.model_copy(
        update={"confidence": "confirmed"}
    )

    result = prioritize_issues([
        probable,
        confirmed
    ])

    assert result[0].confidence == "confirmed"
    assert result[1].confidence == "probable"


def test_compute_statistics():

    issues = [
        make_issue(
            "dependencies",
            "architecture",
            "DEP001",
            severity="high"
        ),
        make_issue(
            "technical_debt",
            "quality",
            "QUAL001",
            severity="medium"
        ),
        make_issue(
            "technical_debt",
            "quality",
            "F401",
            severity="low"
        )
    ]

    stats = compute_statistics(issues)

    assert stats["total_issues"] == 3

    assert stats["by_severity"] == {
        "high": 1,
        "medium": 1,
        "low": 1
    }

    assert stats["by_category"]["architecture"] == 1
    assert stats["by_category"]["quality"] == 2
    assert stats["by_category"]["security"] == 0

    assert stats["by_agent"]["technical_debt"] == 2

    assert stats["by_confidence"]["probable"] == 3


def test_count_unique_files():

    first = make_issue(
        "security",
        "security",
        "SEC001"
    )

    second = first.model_copy(
        update={"rule_id": "SEC002"}
    )

    third = first.model_copy(
        update={"file": "config.py"}
    )

    stats = compute_statistics([
        first, second, third
    ])

    assert stats["total_issues"] == 3
    assert stats["affected_files"] == 2


def test_empty_statistics():

    stats = compute_statistics([])

    assert stats["total_issues"] == 0
    assert stats["affected_files"] == 0

    assert stats["by_severity"] == {
        "high": 0,
        "medium": 0,
        "low": 0
    }

    assert prioritize_issues([]) == []

    assert group_issues_by_category([]) == {
        "architecture": [],
        "quality": [],
        "security": []
    }