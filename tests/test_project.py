from pathlib import Path
import pytest
from project.model import Project

def test_project_round_trip(tmp_path: Path):
    path=tmp_path/"sample.msrproj"
    project=Project.create("Sample",30,1,1920,1080)
    project.save(path)
    loaded=Project.load(path)
    assert loaded.id==project.id and loaded.name=="Sample"
    assert loaded.width==1920

def test_empty_project_name_is_rejected():
    with pytest.raises(ValueError): Project.create("   ")

def test_invalid_json_is_actionable(tmp_path: Path):
    path=tmp_path/"broken.msrproj"; path.write_text("{invalid",encoding="utf-8")
    with pytest.raises(ValueError,match="Cannot read project file"): Project.load(path)
