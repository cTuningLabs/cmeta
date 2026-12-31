# Dated records

Any artifact may keep what is known about it as **dated records**: small files in a folder of a day or of a moment.
Nothing in them is ever written over. A new value is a new entry, a correction is a new entry, and a person's word
"this one is right" is a new entry - so every earlier answer can be given again.

```
demo.gpu/a100/ck/
  20270101/facts.yaml                 an entry of a day (an import, or written by hand)
  20270305-141502/facts.yaml          an entry of a moment (UTC): what ck_add writes
  20270306-080000/marks.yaml          a correction, or a person's word about an earlier entry
```

A file holds a list of records, each with a `name`, or one whole dictionary:

```yaml
list:
- {name: price, value: 100, source: import}
- {name: power, value: 700}
```

The files are YAML or JSON. In a protected repository they are sealed like every other file; the names of the folders
stay readable (section 8 of [protected-repositories.md](protected-repositories.md)).

## Reading

```bash
cx demo.gpu ck a100                               # what holds today
cx demo.gpu ck a100 --as_at=20270301              # what held on that day
cx demo.gpu ck a100 --as_at=20270305-1415         # to the minute or the second, in UTC
cx demo.gpu ck a100 --as_at=2027-03-05T15:15:30+01:00   # ... or in any time zone
cx demo.gpu ck a100 --as_at=20270301 --known_at=as_at   # what a read on that day answered
cx demo.gpu ck a100 --timeline                    # the entries as they stand, corrections beside what they correct
cx demo.gpu ck a100 --explain                     # which entry each value came from, and what was set aside
```

- **Every variable by itself.** Of the entries up to the date, each variable takes its latest value: a price written in
  the morning and a power written in the afternoon are both there.
- **`start_date`** in a record says since when its value holds, when that is not the day it was written. It is used
  from that day on. A read that names no day is a read as of today where people wrote into the artifact; where imports alone
  wrote it counts everything that is there, a value of a later day too, as it always did.
- **`--as_at` and `--known_at` are two questions.** `--as_at` is the moment asked about, `--known_at` how much of what
  was written counts. Without `--known_at` everything known today counts: a mistake found later is corrected in every
  read of the past too. With `--known_at=as_at` a read gives what it gave then.
- **The hour, the minute and the second** count for every command that reads dated records: `cx <category> <command> ...
  --as_at=2027-03-05T15:15:30+01:00` computes with what held at that second. A time without a zone is UTC, as the names of
  the entries are; people in different places write their own clock with its zone (`+01:00`, `-05:00`, `Z`). An entry named by its
  day alone (`20270305`) stands at the start of that day. (Code that takes the date of the run as a day, `pr.as_at()`, gets the day.)
- A whole dictionary counts as a whole from day to day; copies of one day are put together, variable by variable.
- The answer carries `as_at`, `known_at` and a `hash`: given back, the two moments give the same answer and the same
  hash, whatever was written since. (An entry named by its day alone counts as known at the end of that day. Where today has
  such an entry, an answer of today may still change until the day is over.)
- A file that the read goes by and that does not parse stops the read, with its name and the line: a value is never guessed
  from what is left of it. Mend the file, or set the entry aside (`ck_mark --entry=<entry> --skip`).

From Python: `from cmeta import protected as pr`, then `pr.records(path, as_at)`, `pr.snapshots(path, as_at)` and
`pr.state(path, as_at, known_at)` (all of it at once).

## Writing

```bash
cx demo.gpu ck_add a100 --file=facts --name=price --value=104        # a new value
cx demo.gpu ck_fix a100 --entry=20270101 --file=facts --name=price --value=95 --reason="a typing mistake"
```

`ck_add` says what holds from now on. `ck_fix` corrects a past entry: the new value stands at the place of the entry that
was wrong, also when that one was a correction itself. The wrong entry stays as it is. `--file=facts` means the file of that
name that is there (`facts.yaml`, `facts.yml` or `facts.json`).

One variable written like this carries a few things that no person has to type:

| key | what it says |
|---|---|
| `by` | who wrote it, `<alias>,<UID>`: `--by`, else the key `person` of the default config (`cx config set default --meta.person=<alias>,<UID>`); a server names the person who is signed in |
| `at` | when, with the time zone of the writer |
| `saw` | which values of this variable stood there when it was written |
| `knew` | which words of people about them were there (their entries; an empty list: none) |

In a file that is a whole dictionary, the one variable is set by a mark of the new entry; no copy of the whole file is
written. Several records at once (`records`), or a whole dictionary (`--data`), are written as they come: that is what an
import does.

## Two people, one variable

Two people work on two copies of a repository, or within the same minute. One writes the price 106, the other 110. Which one
is right is not a question for a program - but no computation has to wait for the answer:

1. **Both values are kept.** Nothing is written over and nothing stops.
2. **The later one is used**, and the read says so: `open` in the answer of `ck`, `_also` in the record, `open_values` in
   the answer of any command that computed with it, and a warning on the console.

   ```
   cMeta warning: a value with another one beside it is used here, and nobody has decided yet:
     demo.gpu a100, facts.yaml:price = 110 (ben, 2027-03-05T17:30:00+01:00) - also 106 (ann, 2027-03-05T17:00:00+01:00)
       the right one: cx demo.gpu ck_mark a100 --id=b0fb27cbae6203b1 --right   (or --id=5755c028f1d809be)
   ```

3. **A person decides**, at any time:

   ```bash
   cx demo.gpu ck_open                                               # what waits for a word, over all artifacts
   cx demo.gpu ck_open --by=me                                       # ... where I wrote one of the values
   cx demo.gpu ck_mark a100 --id=5755c028f1d809be --right --reason="the contract says so"
   cx demo.gpu ck_mark a100 --id=b0fb27cbae6203b1 --wrong
   cx demo.gpu ck_mark a100 --id=5755c028f1d809be --undecided        # the word taken back
   ```

When is there a question at all? Only when neither writer had seen the other's value (`saw`):

- different variables: both count, no question;
- the second writer saw the first value: it is replaced, no question;
- both wrote the same value: no question;
- a value for a later time (`start_date`): it counts from that day on, no question - and a value written in the meantime for
  today does not take the plan away. Two plans for one day are a question from that day on (before it,
  `--as_at=<that day>` shows them);
- somebody who sees both writes a new value: that decides.

A record **without** `saw` - an import, a file written by hand - replaces the earlier ones without `saw`, as it always did.
It does not silently replace what a person wrote: the later one is used and the read asks. An import that only repeats a value
which a person had seen and replaced, or decided against, changes nothing; one that says something new is a question, also
when an older import had said it before.

**Right** sets aside what stands beside the value when the word is given. A new value whose writer did not know the word is a
question again, and until it is settled the value said to be right stays in use: say `--right` once more, or decide for the
other one. (Where the right value was corrected in the meantime, the later value is used until then.) A value that somebody
replaced knowingly cannot be said to be right afterwards; write it as a new value.
**Wrong** takes the value out, with every record beside it that says the same. What it had replaced stands again in its place:
the value from before, or one more value to decide about where others stand there too. A correction (`ck_fix`) of the value
said to be right goes on in its place; one that is said to be right itself is a value like any other. A word that is there already is not written twice.

**Words of several people** go by the same rule as values: a word takes the place of the words about that value which its
writer knew, and all that are left count together. Words that contradict each other then decide nothing, and the question
stays - whatever the clocks say about their order:

- two people said "right" about two values (the later word's value is used until it is settled);
- one said "right" and another one "wrong" about the same value; where nothing else stands beside it, the value that would
  stand without it is shown as the other one (or that there would be none);
- somebody said "wrong" about one value and so left the others standing, and every one of those was called wrong too, at least
  one of them by somebody who did not know that word.

The next word, by a person who sees them, decides. Two people who each say of both values that they are wrong agree: the value
from before counts again.

A word always comes after the words that are there about the variable, also when the clock of its machine is behind (`at` in
it says when it was given; its entry is then named a second after the last one). So a machine whose clock is far ahead
delays nobody, but an entry of it is not part of a read `--known_at` an earlier moment: keep the clocks right.

A strict read (`--strict`) takes open values as an error, for a run that must not go on with them.

**An entry deleted by hand** costs at most one question more: every other entry is complete by itself.

**Two versions of one file.** Where an exchange of two copies finds one file changed on both sides, it keeps both: the second
one beside the first, as `facts~20270305-160000-3f9a12bc45de.yaml`. A reader takes them as one file, with the variables of
both; only a variable that both people changed is a question. (The exchange writes into `_versions.yaml` of the entry which
values of each version somebody wrote over - 12 digits of each, no value. A value that somebody writes into one of the files
after that is not among them: it counts at once. Where the exchange does not know it, or the file is lost, a person is asked
about each variable that differs.) Either of the two files can be deleted: the other one goes on alone.

**On a page.** `/browse` says how many values need a decision and shows them, with the buttons **This one is right** and **This
one is wrong** for a person who may write there; the page of an artifact shows its own. In a protected repository a person who
holds its key sees and decides them too, and the word is written sealed; without the key nothing of them is shown. In a home
with many dated records the first look takes a moment, in the background; what it found is kept in `cache::cserver--browse`
(`decisions_index.json`: digits of the paths and of the state of their files, no name and no value; when it is lost, the next
start looks again).

## What a program has to do

Nothing. `pr.records()` and `pr.snapshots()` give one value for each variable, as before, and the call that computed with an
open value carries `open_values` in its answer. A page that lets people decide calls two functions, with the person who is
signed in as `by` (never a name that came with the request):

```python
pr.open_of(path)                                                        # what waits for a word
pr.ck_word(path, 'valid', id = '5755c028f1d809be', by = person, reason = '...')   # or 'skip', 'unskip'
pr.ck_say(path, 'facts.yaml', {'name': 'price', 'value': 108}, by = person)       # a new value
```
