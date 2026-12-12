from engevals import harness, prereg

def identical_write(path, text):
    assert path.read_text() == text, f"would change tracked file: {path}"

harness.write_atomic = identical_write
raise SystemExit(prereg.main(["findings"]))
