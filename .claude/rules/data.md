---
paths: ["src/trading_system/data/**", "src/trading_system/validation/**", "data/**"]
---
# Rules for data
- Never edit files in `data/raw/`; they are the immutable source copies.
- Never change values silently: log a `TransformationRecord` and keep the raw file.
- New providers: document terms of use/licence in docs/THIRD_PARTY_AUDIT.md before writing code;
  the core must keep working offline with CSV and synthetic data.
- Pandas ≥ 3 stores datetimes in variable units: use `.as_unit("ns")` before `asi8` arithmetic.
