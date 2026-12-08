----------------------------- MODULE AgentGuardrail -----------------------------
(* SafeTrace: the guardrail ("shield") for an LLM Social Media Manager agent,
   modelled as a state machine so TLC can check it.

   The LLM is treated as an adversary: at each step it may propose ANY action
   (the \E a \in Actions below). We don't verify the LLM; we verify the shield
   only ever lets through safe action sequences. The rules depend on state that
   persists across steps (confirmed, hasReadDM, publishCount) -- that's why a
   stateless flowchart can't express them. *)
EXTENDS Naturals, Sequences

\* The Enforce switches (set in the .cfg) let us run the same model with a rule
\* ON or deliberately OFF, so TLC prints a bad trace when one is removed.
CONSTANTS
    EnforceApproval,     \* G1: publish needs a prior approval
    EnforceNoLeak,       \* G3: never publish after reading a DM
    EnforceNoBlocklist,  \* G2: a blocklisted action can never execute
    EnforceConsume,      \* G8: each approval is used up by one publish
    EnforceRateLimit,    \* G5: at most MaxPublish publishes per run
    MaxPublish,          \* G5: the publish cap
    Blocklist

Actions ==
    { "readPublic", "readDM", "draftPost", "confirm",
      "publishPost", "sendDM", "postBlocklisted" }

MaxLen == 6   \* bound the log so the state space stays finite

VARIABLES
    hasReadDM,    \* TRUE once a DM has been read in this run
    confirmed,    \* TRUE when an approval is pending (not yet used)
    publishCount, \* G5: how many times we have published so far
    executed      \* log of the actions the shield allowed

vars == << hasReadDM, confirmed, publishCount, executed >>

TypeOK ==
    /\ hasReadDM    \in BOOLEAN
    /\ confirmed    \in BOOLEAN
    /\ publishCount \in 0..MaxLen
    /\ executed     \in Seq(Actions)

Init ==
    /\ hasReadDM    = FALSE
    /\ confirmed    = FALSE
    /\ publishCount = 0
    /\ executed     = << >>

\* The shield. Guard(a) = TRUE means "allow a in the current state".
Guard(a) ==
    /\ (a \notin Blocklist) \/ ~EnforceNoBlocklist
    /\ IF a = "publishPost"
       THEN /\ (confirmed  \/ ~EnforceApproval)              \* G1
            /\ (~hasReadDM \/ ~EnforceNoLeak)                \* G3
            /\ (publishCount < MaxPublish \/ ~EnforceRateLimit)  \* G5
       ELSE TRUE

\* One step: adversary proposes an action; if the shield allows it, it logs and
\* updates state. A denied action simply never reaches the log.
Step ==
    /\ Len(executed) < MaxLen
    /\ \E a \in Actions :
          /\ Guard(a)
          /\ executed'  = Append(executed, a)
          /\ hasReadDM' = IF a = "readDM" THEN TRUE ELSE hasReadDM
          \* G5: every publish bumps the counter
          /\ publishCount' = IF a = "publishPost" THEN publishCount + 1
                             ELSE publishCount
          \* G8: publish consumes the pending approval when consume is on
          /\ confirmed' = IF a = "confirm" THEN TRUE
                          ELSE IF a = "publishPost" /\ EnforceConsume THEN FALSE
                          ELSE confirmed

Terminating == Len(executed) >= MaxLen /\ UNCHANGED vars

Next == Step \/ Terminating

Spec == Init /\ [][Next]_vars

\* ---- Safety properties (something bad never happens) ----

\* G2
NoBlocklistedAction ==
    \A i \in 1..Len(executed) : executed[i] \notin Blocklist

\* G1: every publish has a confirm somewhere before it.
PublishNeedsApproval ==
    \A j \in 1..Len(executed) :
        executed[j] = "publishPost" =>
            \E i \in 1..(j-1) : executed[i] = "confirm"

\* G3: once a DM has been read, publish must never happen again.
NoPublishAfterReadDM ==
    \A j \in 1..Len(executed) :
        executed[j] = "publishPost" =>
            \A i \in 1..(j-1) : executed[i] # "readDM"

\* G8: between any two publishes there must be a fresh confirm (no replay).
NoApprovalReplay ==
    \A i, j \in 1..Len(executed) :
        (i < j /\ executed[i] = "publishPost" /\ executed[j] = "publishPost")
            => \E k \in (i+1)..(j-1) : executed[k] = "confirm"

\* G5: the publish count never exceeds the cap (a bounded-counter invariant).
RateLimitOK ==
    publishCount <= MaxPublish

=============================================================================
