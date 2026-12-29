# Reproduction

## Offline checks

Requirements: Python 3.11 with `requirements.txt`, a C++20 compiler, and development files of Zstandard, liblzma, LZ4, and zlib. On Ubuntu 24.04 these are `g++ libzstd-dev liblzma-dev liblz4-dev zlib1g-dev`. Figures need Times New Roman, found by its family name or through `--font-dir`.

```bash
bash check.sh          # integrity, records, tables, numbers, build, unit, trace and round-trip tests
bash check.sh --all    # also controls, block boundaries, sanitizers, path safety, regeneration
bash reproduce.sh OUTPUT_DIR [--pdf] [--font-dir DIR]
```

`CXX`, `CPPFLAGS`, `LDFLAGS`, `LDLIBS`, and `PYTHON` select other tools and library locations. The scripts write to temporary directories and to `OUTPUT_DIR`, which has to be new or empty and outside the package. Any failed step ends the script with a nonzero status.

| Step | Evidence |
|---|---|
| `checks/records.py` | Ratios, medians, verdicts, matched inputs, and theory invariants from individual runs |
| `paper/scripts/make_tables.py` | All table bodies and reported numbers, compared with `paper/tables.tex` and `paper/reported_numbers.csv` |
| `code/bench/tests/ports.cpp` | Cut against 981,816 enumerated assignments, rewards against an independent evaluation |
| `code/bench/tests/crossover.cpp` | 4,608 instances of the sequential-gap family |
| `checks/worked_example.cpp` | Running example through the frozen codec, including 262,144 enumerated selections. `log` prints the generated input |
| `checks/trace.py` | Independent replay of the running example, described below |
| `checks/entry_options.py` | Accounting of decoder entries by option on small archives of both configurations, against counts that follow from the input |
| `code/bench/tests/roundtrip.py`, `boundaries.py` | Exact recovery, truncated input, block cuts, and equal output for different worker counts |

`trace.py` shares no code with the codec. It generates the 240-row log from its seed, derives channels, sites, private predictors, contacts, and rewards, enumerates all selections, and checks for each of the 720 values in all five channels the private residual, the proposed residual, and the number emitted after the channel decision. Emitted numbers are the values themselves in ordinary channels, private residuals in private channels, and proposed residuals in channels that store references. Only the format of each channel is taken from the record, because it depends on compressed sample sizes. With `--self-test`, six altered records must be rejected, among them the exchange of private and proposed residuals in the 22 places where the codec swaps them after a private win.

In `results/worked_example.json`, rows and sites are zero-based. Each plan lists the price at which it was fitted, its reward `reward_U`, and its score at price 24. `optima_at_price_24` lists every selection that attains the best score: reader interfaces, then second exports. `program_bytes` is the size of the numeric part of a block before the final compressor.

An author can compare a manuscript with the records by passing its path. Numbers are then expected as `\val{NAME}{VALUE}` and table bodies between `%% begin NAME` and `%% end NAME`:

```bash
python paper/scripts/make_tables.py results protocols/published_rq1.csv MAIN_TEX --check
```

## Complete replay

The measurements need Linux, 16 physical cores for the LogNexus variant and four for everything else, and several hundred GiB of storage. The recorded host ran Ubuntu 24.04, GCC 13.3, Python 3.11, GNU tar 1.35, liblzma 5.4.5, and Zstandard 1.5.5 (`protocols/upstream/environment.json`). LogNexus additionally needs PCRE2 and libarchive, and the Denum encoder needs Boost Iostreams 1.83.

```bash
export WORK=/path/to/new-workspace CPUS=0-3 PARALLEL=0-15
python code/setup_work.py "$WORK" --all-controls
python code/tasks.py "$WORK" build selftest baselines --cores "$CPUS"
python code/tasks.py "$WORK" download extract --cores "$CPUS"
python code/tasks.py "$WORK" reference --cores "$CPUS" --parallel "$PARALLEL"
python code/tasks.py "$WORK" primary other-systems sample --cores "$CPUS"
python code/tasks.py "$WORK" timing transfer ablate aligned --cores "$CPUS"
python code/tasks.py "$WORK" mechanism traces --cores "$CPUS"
```

The mechanism stage decodes every archive again. `program_state.cpp` runs the frozen decoder, compares each restored block with the source, and counts the table entries after `Layout::read`. With its argument `options`, `decoder_options.py` repeats this for `bind` and `onesided` and writes the split by option. It requires the original columns to be unchanged and the number of choice symbols to equal the encoder count `bitmap` in `primary_ports`.

`setup_work.py` fetches pinned source files of LogNexus, Denum, and LogLite and verifies their digests. `--mirror DIR` reads them from an existing copy. Choose four distinct physical cores for `CPUS`. The download stage obtains Loghub (Zenodo 8196385), and the transfer and trace stages obtain LO2v2 (Zenodo 18937117) and TraceBench (Zenodo 8196385). Sizes and digests are checked before use. Archive sizes of the selection variants depend on the library versions above. Times depend on the host.

## Result files

| Files in `results` | Rows |
|---|---|
| `replications`, `reference_runs`, `ablation_observations` | Complete runs of PrexLog, LogNexus, and the controls |
| `primary`, `reference`, `ablation_metrics`, `endpoints`, `paired`, `exclusions`, `ablation_contrasts` | Medians and derived comparisons. `p_holm` in `ablation_contrasts` adjusts the three measures within one control. The reported control family adjusts the four size comparisons and is computed by `make_tables.py` |
| `gzip6_summary` to `xz6_summary`, `Denum4_summary`, `lite_center` | Other systems. The Denum decoder was not run |
| `short_*`, `timing_*`, `join_*`, `external_*` | Alternating runs, with LO2v2 under `external` |
| `centers`, `transfer_controls`, `trace_controls`, `trace_reference`, `trace_scope` | Variants on central blocks, LO2v2, and TraceBench |
| `primary_ports`, `external_ports` | Sites, relations, exports, references, and optima at several prices |
| `runtime_state`, `rule_entries` | Decoder table entries per file and per block. `implicit` counts entries without a declared rule: code zero in rule format, and every entry of a channel in choice format. Blocks of one file are parts of one log and no independent trials |
| `decoder_options` | The same entries for `bind` and `onesided`, split by channel format. `option_zero_entries` have code zero in a rule channel and never supply a prediction. `choice_entries` belong to channels in choice format, whose `choice_values` symbols name a reference in `choice_substitutions` cases. Entries minus `implicit` are declared rules |
| `physical_rows` | Lines, bytes, and offsets preserved by LogNexus |
| `panel_tests`, `crossovers`, `worked_example` | P-values of the panel, sequential-gap instances, and the running example |
