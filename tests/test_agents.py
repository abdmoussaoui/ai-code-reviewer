from src.agents.dependencies import dependency_agent
from src.agents.technical_debt import technical_debt_agent
from src.agents.security import security_agent
from src.agents.synthesis import synthesis_agent


def test_dependency_agent():
    assert "dependency_issues" in dependency_agent({})


def test_technical_debt_agent():
    assert "quality_issues" in technical_debt_agent({})


def test_security_agent():
    assert "security_issues" in security_agent({})


def test_synthesis_agent():
    assert "final_report" in synthesis_agent({})