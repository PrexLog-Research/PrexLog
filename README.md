# PrexLog

PrexLog is a lossless log compressor. Numeric fields can refer to the field beside them or to an earlier value with the same key. A minimum cut chooses the reference of every field together with the values that each field exports, and charges a price for a second export. This package accompanies the paper *PrexLog: Priced Exports of Shared Fields for Lossless Log Compression*.

## Quick start

```bash
python3 -m pip install -r requirements.txt
bash check.sh
bash reproduce.sh /path/to/new-directory --pdf
```

`check.sh` compiles the codec, runs its tests, and compares all table bodies and reported numbers with the recorded data. `check.sh --all` adds the selection controls, sanitizers, block boundaries, and path tests. `reproduce.sh` writes the tables, the numbers, and with `--pdf` the figures to a new or empty directory. Both take a few minutes at most and need neither network nor logs. [REPRODUCE.md](REPRODUCE.md) lists the dependencies and the complete replay.

## Compress a log

```bash
g++ -std=c++20 -O3 -DNDEBUG -pthread '-DVARIANT="variants/binding.hpp"' code/bench/chunkio.cpp -o prexlog -lzstd -llzma -llz4 -lz
./prexlog enc bind 4 100000 input.log archive
./prexlog dec 4 archive restored
```

The arguments of `enc` are the method, the number of workers, the lines per block, the input, and a new output directory. Block `i` is restored to `restored/chunk_i.log`. Concatenating the blocks in numeric order gives the input.

## Contents

| Path | Content |
|---|---|
| `code/bench` | Codec, block format, measurement driver, and unit tests |
| `code/bench/variants/binding.hpp` | Lexer, relations and rewards (`Contracts`), selection (`PortPlan`), rule tables (`Tape`), encoder and decoder |
| `code` | Acquisition, LogNexus and Denum replay, accounting, and orchestration |
| `checks` | Record consistency, worked example with its independent replay, entry accounting, library and path tests |
| `paper` | Reference copies of the tables and reported numbers, and the programs that generate tables and figures |
| `protocols` | Experimental protocol, input digests, published reference values, and pinned upstream sources |
| `results` | One row per run, file, or partition. No log content |

## Names

The paper and the program use different names for the same variants: PrexLog is `bind`, Private is `private`, Rigid is `rigid`, Unrestricted is `onesided`, and ICM is `icm`. In the result tables, `LN` is LogNexus and `LNP` its configuration on 16 cores. A second export is a `dual` or `extra` port, a relation is a `link`, and a price is a `tariff`.

Three objects have similar names. The columns `free_*` in `results/*_ports.csv` describe the reward-maximal selection with the fewest second exports, which was solved and not encoded. The method `onesided` is an encoded control without the condition on suppliers: a reader selects one interface and may use every supplier that it finds there. The method string `free` of the program sets the class fee to zero and is not used in the paper.

## Main results

| Measure over 16 Loghub files | LogNexus | PrexLog | Files in favor |
|---|---:|---:|---:|
| Archive bytes | 594,938,452 | 461,610,450 | 13 |
| Mean compression ratio | 88.18 | 95.94 | 13 |
| Mean encoding speed (MiB/s) | 19.02 | 78.16 | 16 |
| Mean decoding speed (MiB/s) | 8.49 | 432.05 | 16 |
| Files restored byte by byte | 1 | 16 | |

On 16 runs of LO2v2, LogNexus archives are smaller in every case, 5,405,148 against 5,816,334 bytes in total.
