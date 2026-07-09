import json
from pathlib import Path
import pytest
from pipeline.schemas import IngestedThread

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def load_fixture(name: str) -> IngestedThread:
    data = json.loads((FIXTURES_DIR / name).read_text())
    return IngestedThread(**data)


@pytest.fixture
def thread_divergence() -> IngestedThread:
    return load_fixture("thread_divergence.json")


@pytest.fixture
def thread_agreement() -> IngestedThread:
    return load_fixture("thread_agreement.json")


@pytest.fixture
def thread_out_of_scope() -> IngestedThread:
    return load_fixture("thread_out_of_scope.json")
