# A one-byte lesson

With the skill loaded, start in the directory containing its `SKILL.md`:

```text
/rederive --rtl --top byte_slot examples/rtl
```

From another working directory, replace `examples/rtl` with the path to the
installed skill's `examples/rtl` directory.

The sender can offer one byte per rising edge. The receiver can pause. You
have room for one byte, and a sender must hold an offer until accepted.
How would you keep a pause from losing a byte?

<details>
<summary>Worked conversation and instructor key — predict first</summary>

**Learner:** I’ll store the byte and say I can’t accept another until it's gone.

**Tutor:** The receiver is ready for a byte every edge. What throughput can
your rule sustain once the slot fills?

**Learner:** Only one every two edges. I need to be able to take a replacement
on the same edge the receiver takes the old one.

**Tutor:** A is stored, B is offered and the receiver pauses for one edge.
Which byte do you expect to be stored after that edge based on your rule?

**Learner:** A. It can't leave, so there's no room to accept B.

**Tutor:** At the next edge the receiver is ready and B is still offered.
Which byte does the receiver take at that edge?

**Learner:** B, since it arrives then.

**Tutor:** Focus on the instant just before the edge. Which byte is visible then?

**Learner:** A. So the receiver takes A, and B replaces it after the edge.

**Tutor:** That's simultaneous dequeue and enqueue. What rule must hold
whenever a pending byte can't leave and reset is inactive?

**Learner:** Keep the stored byte valid and unchanged until it can leave.
Never overwrite an accepted byte before it retires.

**Tutor:** Want the source locations?

**Learner:** Yes.

**Tutor:** In [byte_slot.sv](../examples/rtl/byte_slot.sv):

- `R1:byte_slot.sv:14–15 :: byte_slot.in_ready / out_valid` — capacity and visibility.
- `R1:byte_slot.sv:17–21 :: byte_slot.full` — rising-edge occupancy and reset priority.
- `R1:byte_slot.sv:22–23 :: byte_slot.out_data` — accepted payload capture.

### Instructor check (derived from RTL, not simulation)

Inputs settle before each rising edge. Reset masks both interfaces immediately
but clears occupancy only at the edge. A transfer needs both valid and ready at
that edge. A and B denote different byte values. A dash means no valid byte,
not a zero value.

```text
edge  reset  offer  receiver ready  before  accepted  retired  after
  0     1      -          0           ?        -         -       -
  1     0      A          0           -        A         -       A
  2     0      B          0           A        -         -       A
  3     0      B          1           A        B         A       B
  4     0      -          1           B        -         B       -
```

On edge 3 both transfers happen. The old output is sampled before the new
payload is committed. At edge 4 the payload register still holds B after the
edge, but the slot is empty. From edge 1 onward, accepted count minus retired
count equals occupancy.

**Learning note:** Predicted B departed on edge 3; a timing hint separated
sampling from update (`guided`). “Never overwrite an accepted byte before it
retires.”

</details>

## Unaided transfer: a different buffer

**Tutor:** In this hypothetical design, a two-entry, in-order buffer holds A.
The producer has one credit. Each send requires a credit **before** the rising
edge, consumes it and appends a byte at that edge. B is sent on edge 1. C is
waiting from then on. The consumer removes only A, on edge 2. Its returned
credit becomes visible to the producer only **after** edge 3, when the
register updates settle. There are no other events or restrictions.
What is your reasoning for the earliest edge on which C can be sent?

<details>
<summary>Transfer dialogue and instructor key — predict first</summary>

**Learner:** Edge 4. The removal frees space on edge 2, but before edge 3
the producer still has no credit. Edge 4 is the first edge with permission.

**Tutor:** What safety rule from the one-byte design still applies?

**Learner:** Don't overwrite an accepted byte that hasn't retired. B stays
ahead of C.

**Tutor:** Right. The one-byte slot can use a departure at the same edge
to authorize a replacement. Here physical space and permission to send
become available at different times.

```text
edge  credits before  sent  removed  contents after  credits after
  1          1          B      -          AB               0
  2          0          -      A          B                0
  3          0          -      -          B                1
  4          1          C      -          BC               0
```

**Learning note:** Slot prediction `guided`; delayed-credit transfer `unaided`.
If a hint was needed, record `aided` instead and revisit with a new return
delay before counting the concept as independent.

</details>
