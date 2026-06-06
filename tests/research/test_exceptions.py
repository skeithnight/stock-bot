from idx_alpha.research.exceptions import ResearchError, ResearchReplayError, ResearchStateError

def test_exception_hierarchy():
    assert issubclass(ResearchReplayError, ResearchError)
    assert issubclass(ResearchStateError, ResearchError)
    assert issubclass(ResearchError, Exception)
