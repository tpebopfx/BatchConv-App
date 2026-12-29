import pytest

from scripts.android_gradle import before_apk_assemble


@pytest.mark.parametrize("quote", ["'", '"'])
def test_gradle_namespace_is_idempotent(tmp_path, monkeypatch, quote):
    monkeypatch.chdir(tmp_path)
    path = tmp_path / "build.gradle"
    source = f"android {{\n    namespace {quote}org.batchconv.batchconv{quote}\n    compileSdk 36\n}}\n"
    path.write_text(source)
    before_apk_assemble(None)
    before_apk_assemble(None)
    assert path.read_text() == source.replace("namespace ", "namespace = ")
    path.write_text(source * 2)
    with pytest.raises(ValueError, match="Multiple Android"):
        before_apk_assemble(None)
    assert path.read_text() == source * 2
    other = source.replace("org.batchconv.batchconv", "example.unrelated")
    path.write_text(other)
    before_apk_assemble(None)
    assert path.read_text() == other
