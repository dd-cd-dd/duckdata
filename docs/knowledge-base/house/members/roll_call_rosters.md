# Rosters from roll calls

`roll_calls` and `roll_call_members` have 438 House roll calls, from 1990-01-23 to 2026-12-21, with 189,332 entries. They are here for who sat in the House on a day, not for the votes: the first roll call of each month and the last of each year, of the several hundred a year that the [Clerk](https://clerk.house.gov/Votes) publishes. Read on 2027-01-01.

## What is landed

- 10 to 14 a year, fewer where a month had none. November and December 2007 are missing: the Clerk links them but [does not serve them](../../../sourcing/house/MEM_member_lists.md#roll-call-rosters).
- `filename` is the file's path, `evs/2026/roll001.xml`. Three days have two: the first of December and the last of the year.
- A Member who served less than a month can be missing.
- The totals of every roll call equal the count of its entries.

## Who is on the roll

Every Member then in office and able to vote, present or not: 427 to 435 from the States, in the middle 432. Fewer than 435 means vacant seats, or the Speaker.

- **The Speaker is listed only when voting.** [Rule I, clause 7](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf) does not require it. `role` is `speaker` on 69 entries, and no roll call has more than one; in the other 369 the Speaker is not marked and may not be there at all. Look them up in another source.
- **Delegates and the Resident Commissioner vote only in the Committee of the Whole,** and only when the rules of that Congress allow. Their `state` is `XX`. Before 2003 the name has the territory: `Norton (DC)`.

| Congresses | Delegates vote in the Committee of the Whole | Here |
|---|---|---|
| 103rd (1993-1994) | Yes | Three roll calls with 5 each |
| 104th to 109th | No | |
| 110th and 111th (2007-2010) | Yes | One, 2008-08-01, with 5 |
| 112th to 115th (2011-2018) | No | Eight in that Committee, none with Delegates |
| 116th (2019) on | Yes | One, 2023-03-01, with 6 |

  The rule is [Rule III, clause 3](https://rules.house.gov/sites/evo-subsites/rules.house.gov/files/documents/houserules119thupdated.pdf); its history is in the [House Manual](https://www.govinfo.gov/content/pkg/HMAN-118/pdf/HMAN-118.pdf), § 675, as of the 118th Congress. Where their votes decide a question, the House votes again without them.
- **`committee` instead of `chamber`** marks a vote in the Committee of the Whole, but only on 10 roll calls since 2008. The three of 1993 and 1994 have `chamber`, though Delegates voted.
- **Members-elect** may be on a Congress's first roll call before the oath.

## What a vote says

| `vote_type` | Roll calls | `vote` |
|---|---:|---|
| `2/3 YEA-AND-NAY` | 227 | `Yea`, `Nay`, `Present`, `Not Voting` |
| `YEA-AND-NAY` | 132 | The same |
| `3/5 YEA-AND-NAY` | 1 | The same |
| `RECORDED VOTE` | 39 | `Aye`, `No`, `Present`, `Not Voting` |
| `2/3 RECORDED VOTE` | 2 | The same |
| `QUORUM` | 37 | `Present`, `Not Voting` |

- **`Yea` and `Aye` mean the same,** as do `Nay` and `No`. The word tells how the vote was called for.
- **2/3** is the majority needed, mostly to suspend the rules. Such votes are on little disputed bills, so these 438 are no sample of how Members vote.
- **`Not Voting` proves membership** on the day, as much as a vote.
- **None here is the election of a Speaker.** That roll call has candidates' names as votes and no yeas or nays, and it follows the quorum call that is a Congress's first.

## Names before 2003

`name_id` is the Bioguide ID from 2003-01-07 on. The 65,808 entries before it have a name, a party and a state. `sort_field` and `unaccented_name` start then too.

- No roll call has the same name twice for one state.
- **A name is as short as the House of that day allows.** `Smith (NJ)` among several, `Hoyer` alone. 168 of the 1,258 people since 2003 have more than one spelling, as namesakes come and go. So never group by `name`.
- **The clean [`roll_call_votes`](clean_tables.md) has the ID,** `bioguide_id_from` `name`: surname, State and day, and the first name where the roll gives it, lead to one person for 65,796 of the 65,808 votes. Twelve stay null: the two Smiths of Oregon in the 101st Congress, and Julian Dixon, on the roll in December 2000 a week after his death.
- **The Record agrees.** It has the same spelling with GPO's ID for 50,572 of 51,102 votes of 1993 to 2002.

Who was on a roll call, with IDs, whatever its year:

```sql
select v.bioguide_id, v.name, p.name as full_name, v.state, v.party, v.vote
from duckdata.data.house.members.roll_call_votes as v
left join duckdata.data.house.members.persons as p using (bioguide_id)
where v.roll_call_id = 'evs/1999/roll001.xml'
order by v.state, v.name;
```

## Party

`party` is that of the day: `R`, `D` or `I`. Independents are Sanders (1991 to 2006), Emerson (1997-01-07), Goode (2000 to 2002), Amash (from 2019-07-09), Mitchell (2020-12-28) and Kiley (from 2026-04-14). Amash stays `I` after he joined the Libertarians, whom the Directory codes `L`. Jeff Van Drew (D to R) and Parker Griffith (D to R) changed between the other two.

## Coverage against the other lists

On 2026-12-21 the last roll call named 432 people. One, Lauren Boebert, is no longer in `MemberData.xml` of a week later: her seat fell vacant that day. The seats in that file and not on the roll are the six non-voting ones.
