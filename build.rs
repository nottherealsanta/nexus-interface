use std::{env, fs, path::PathBuf};

fn main() {
    println!("cargo:rerun-if-changed=scenarios");

    let scenarios_dir = PathBuf::from("scenarios");
    let mut files: Vec<_> = fs::read_dir(&scenarios_dir)
        .expect("read scenarios directory")
        .map(|entry| entry.expect("read scenario entry").path())
        .filter(|path| {
            path.extension()
                .is_some_and(|extension| extension == "json")
        })
        .collect();
    files.sort();

    let mut generated = String::from("pub const ALL: &[(&str, &str)] = &[\n");
    for path in files {
        let stem = path
            .file_stem()
            .and_then(|stem| stem.to_str())
            .expect("scenario filename must be valid UTF-8");
        let filename = path
            .file_name()
            .and_then(|filename| filename.to_str())
            .expect("scenario filename must be valid UTF-8");
        generated.push_str(&format!(
            "    ({stem:?}, include_str!(concat!(env!(\"CARGO_MANIFEST_DIR\"), \"/scenarios/{filename}\"))),\n"
        ));
    }
    generated.push_str("];\n");

    let out_dir = PathBuf::from(env::var("OUT_DIR").expect("OUT_DIR"));
    fs::write(out_dir.join("scenarios.rs"), generated).expect("write generated scenario table");
}
