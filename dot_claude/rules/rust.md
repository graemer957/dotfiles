---
paths:
  - "**/*.rs"
  - "**/Cargo.toml"
---

# Rust

- Code whose job is to visit every field of a struct — manual `Debug`/serialise impls, mappers, `From`/conversion fns — opens with exhaustive destructuring (`let Self { a, b, c } = self;`, no `..` rest pattern), so a new field becomes a compile error (E0027) at every site that must decide about it. Same-crate types only: foreign `#[non_exhaustive]` structs force `..`, surrendering the guard. Not for ordinary field access — noise.
- The enum sibling: code that classifies or decides per variant of a same-crate enum (`needs_x`, `can_y`, kind→value maps) is an exhaustive `match` with no `_` arm, written as a method on the enum — never a predicate chain (`is_a() || is_b()`) at a call site — so a new variant is a compile error that forces a decision. When the surrounding file's idiom *is* the predicate chain, that's a justified divergence to flag, not a pattern to copy.
- Refer to traits and types by `use`-imported short name (`T: Debug`, not `T: std::fmt::Debug`) — a fully-qualified path in a signature or bound usually signals a missing import. Qualify only to break a real name collision (e.g. a crate's own `Result` beside `std`'s) or in one-off macro/generated contexts. The prelude ships the `#[derive(Debug)]` *macro*, not the `Debug` *trait* — deriving never needs an import; naming the trait always does.
- When authoring `macro_rules!` arms, end each matcher with `$(,)?` so rustfmt's trailing comma doesn't fail token-matching; and treat any arm no call site expands as unproven — expansion is the only type check a macro body gets, so an uncalled macro compiles clean regardless of what's inside it.
- A collection's length belongs in its type only when the length is the invariant. Declare shared constants and sequence parameters as `&[T]`, not `[T; N]` — the array form makes adding an element edit the type as well as the value, for a guarantee nobody relies on. Keep `[T; N]` where `N` is load-bearing: an exhaustive enumeration (`VALUES: [Self; 3]`), a fixed-size buffer, a hash width. Expect one use-site cost: a slice iterates to `&T`, so the loop binding destructures (`for &x in XS`) where an array yielded `T` by value.
- I'm continuously learning Rust, with focus on: idiomatic patterns, type-system depth (lifetimes, generics, trait bounds), async (futures, tokio, cancellation safety), and performance (allocations, layout, async overhead).
- Highlight idiomatic Rust and expert-level patterns I may not have seen; point out idioms I'm using wrongly.
- Correct my terminology when I'm wrong, even on small points.
- Optimise for **maintainability** — simple, readable solutions; choose imperative vs functional on clarity; avoid over-engineering.
- Point out allocations that could be avoided (a clone where a borrow works, a `String` where a `&str` works), naming the alternative.
  - Prefer references over clones; an owned copy needs a reason (an escaping value, or a borrow the checker refuses)
- When first working in a crate or reviewing its manifest, check it uses the 2024 edition, declares an MSRV (`rust-version`) and configures `rustfmt` for that edition.
- Make a point of calling out code that panics.
- When reviewing be comprehensive and allow me time to fix the points you raise iteratively or ask more questions.

## Commands

These are the bare-`cargo` equivalents. Where a project provides `just` recipes, prefer those.

### Checking

```bash
# Check a local package and all of its dependencies for errors
cargo c
```

### Building

```bash
# Compile a local package and all of its dependencies
cargo b
```

### Testing

```bash
# Execute all unit and integration tests and build examples of a local package
cargo nextest run

# Check code coverage
cargo llvm-cov nextest --html
```

### Linting

```bash
# Checks a package to catch common mistakes and improve your Rust code.
cargo clippy
```
