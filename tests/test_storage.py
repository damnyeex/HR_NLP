import json
from pathlib import Path

from core.models import DocumentResult, Entity
from core.storage.export import export_csv, export_json
from core.storage.storage import delete_result, init_db, load_results, save_result


def test_sqlite_round_trip_and_local_file_copy(tmp_path: Path) -> None:
    db_path = tmp_path / "test.sqlite"
    source = tmp_path / "resume.txt"
    source.write_text("Резюме Python разработчика", encoding="utf-8")
    result = DocumentResult(
        file_name=source.name,
        file_path=str(source),
        extracted_text="Резюме Python разработчика",
        classification=[("Резюме", 0.9), ("Анкета кандидата", 0.05), ("Письмо", 0.05)],
        entities=[Entity("SKILL", "Python", "Python", 0.9)],
        keywords=["python", "разработчик"],
    )

    init_db(db_path)
    save_result(result, db_path)
    loaded = load_results(db_path)
    assert len(loaded) == 1
    assert loaded[0].id == result.id
    assert loaded[0].entities[0].value == "Python"
    assert Path(loaded[0].file_path).exists()
    assert Path(loaded[0].file_path).parent.name == "documents"

    assert delete_result(result.id, db_path)
    assert load_results(db_path) == []


def test_export_csv_has_utf8_bom_and_json_is_valid(tmp_path: Path) -> None:
    result = DocumentResult(
        file_name="resume.txt",
        file_path="/tmp/resume.txt",
        classification=[("Резюме", 0.95)],
        entities=[Entity("SKILL", "Python", "Навыки: Python", 0.9)],
        keywords=["Python", "SQL"],
    )
    csv_path = export_csv([result], tmp_path / "out.csv")
    json_path = export_json([result], tmp_path / "out.json")
    assert csv_path.read_bytes().startswith(b"\xef\xbb\xbf")
    assert ";" in csv_path.read_text(encoding="utf-8-sig").splitlines()[0]
    payload = json.loads(json_path.read_text(encoding="utf-8"))
    assert payload[0]["тип_документа"] == "Резюме"
    assert payload[0]["сущности"][0]["value"] == "Python"
