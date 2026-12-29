# Rules

Vas follows the [Numinosum Works rules for Blood projects](https://github.com/numinosumworks/.github/blob/main/blood/rules.md). They apply only to Numinosum Works projects written in Blood.

Only the owner can approve an exception or change a rule. No exceptions are possible for S1, S4 and S7.

## Exceptions

Each one needs the rule number, the reason and when it will be looked at again.

| Rule | Exception | Reason | Looked at again |
|---|---|---|---|
| L1 | Vas calls the programs `ip`, `nft`, `wg` and `arping` | Blood has no package that changes the network settings of Linux. See [decision 0001](docs/adr/0001-use-the-tools-of-linux.md) | Before the first release, and when Blood has such a package |
| G1 | The [first version](docs/plans/first-version.md) is built directly on the owner's Mac | Local development by the owner | When the first version is done |
