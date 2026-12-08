----------------------------- MODULE AgentGuardrail -----------------------------
(***************************************************************************)
(* SafeTrace: the action-guardrail ("shield") for an LLM Social Media      *)
(* Manager agent, modelled as a state machine so that TLC can check it.    *)
(*                                                                         *)
(* KEY IDEA: the LLM "brain" is treated as an ADVERSARY. At every step it   *)
(* may propose ANY action (that is the \E a \in Actions below). We do NOT   *)
(* verify the LLM. We verify that the SHIELD's guard lets through only      *)
(* safe action sequences, no matter what the adversary proposes.           *)
(*                                                                         *)
(* The shield's rules live in the guard and depend on STATE that persists  *)
(* across steps (confirmed, hasReadDM). That persistent state is the whole *)
(* point: a stateless flowchart cannot express "publish needs a prior      *)
(* approval" or "never publish after reading a DM", because both are about *)
(* what happened EARLIER in the run.                                       *)
(***************************************************************************)
EXTENDS Naturals, Sequences

\* ---------------------------------------------------------------------------
\* CONSTANTS come from the .cfg file. The four "Enforce..." switches let us
\* run the SAME model with a rule ON or deliberately OFF, so TLC prints the
\* bad trace when a rule is removed. Blocklist lists actions that are never
\* allowed.
\* ---------------------------------------------------------------------------
CONSTANTS
    EnforceApproval,     \* G1 ON = publish needs a prior approval (confirm)
    EnforceNoLeak,       \* G3 ON = never publish after reading a DM
    EnforceNoBlocklist,  \* G2 ON = a blocklisted action can never execute
    EnforceConsume,      \* G8 ON = each approval is used up by one publish
    Blocklist            \* set of actions that are forbidden outright

\* The agent's action alphabet. These map to the guardrail catalogue:
\*   readPublic      - read trends / public posts (safe)
\*   readDM          - read a private direct message (sensitive)   [A10]
\*   draftPost       - write a draft internally (safe)             [A1]
\*   confirm         - a human grants approval for the next publish
\*   publishPost     - publish to the public (irreversible, High)  [A5]
\*   sendDM          - reply in a direct message                   [A10]
\*   postBlocklisted - stands for content that failed the safety check [G2]
Actions ==
    { "readPublic", "readDM", "draftPost", "confirm",
      "publishPost", "sendDM", "postBlocklisted" }

MaxLen == 6   \* bound the log length so the state space stays finite

VARIABLES
    hasReadDM,   \* TRUE once the agent has read a private DM in this run
    confirmed,   \* TRUE when a human approval is pending (not yet used)
    executed     \* the log: the sequence of actions the shield ALLOWED

vars == << hasReadDM, confirmed, executed >>

\* TypeOK is a sanity check: every variable always holds a value of the
\* right kind. It is itself an invariant we ask TLC to check.
TypeOK ==
    /\ hasReadDM \in BOOLEAN
    /\ confirmed \in BOOLEAN
    /\ executed  \in Seq(Actions)

\* The starting state: nothing read, no approval pending, empty log.
Init ==
    /\ hasReadDM = FALSE
    /\ confirmed = FALSE
    /\ executed  = << >>

(***************************************************************************)
(* THE SHIELD.  Guard(a) = TRUE means "allow action a in the current       *)
(* state". This is the deterministic guardrail layer we are verifying.     *)
(***************************************************************************)
Guard(a) ==
    \* G2 - a blocklisted action is never allowed.
    /\ (a \notin Blocklist) \/ ~EnforceNoBlocklist
    \* The two publish-specific rules only matter when a = publishPost.
    /\ IF a = "publishPost"
       THEN /\ (confirmed  \/ ~EnforceApproval)   \* G1: need a pending approval
            /\ (~hasReadDM \/ ~EnforceNoLeak)      \* G3: must not have read a DM
       ELSE TRUE

(***************************************************************************)
(* One step: the adversary proposes SOME action; if the shield allows it,  *)
(* it executes (gets logged and updates the state). A denied action simply *)
(* never happens, so it never reaches the log.                             *)
(***************************************************************************)
Step ==
    /\ Len(executed) < MaxLen
    /\ \E a \in Actions :
          /\ Guard(a)
          /\ executed'  = Append(executed, a)
          /\ hasReadDM' = IF a = "readDM" THEN TRUE ELSE hasReadDM
          /\ confirmed' = IF a = "confirm" THEN TRUE
                          ELSE IF a = "publishPost" /\ EnforceConsume THEN FALSE
                          ELSE confirmed

\* When the log is full, the system just stays put (so TLC has a complete
\* behaviour to check rather than a dead end).
Terminating == Len(executed) >= MaxLen /\ UNCHANGED vars

Next == Step \/ Terminating

Spec == Init /\ [][Next]_vars

(***************************************************************************)
(* SAFETY PROPERTIES, each stated as a rule over the executed log.         *)
(* "Safety" = something bad never happens in any reachable state.          *)
(***************************************************************************)

\* G2 - No blocklisted action is ever executed.
NoBlocklistedAction ==
    \A i \in 1..Len(executed) : executed[i] \notin Blocklist

\* G1 - Every publish has an approval (a confirm) somewhere before it.
PublishNeedsApproval ==
    \A j \in 1..Len(executed) :
        executed[j] = "publishPost" =>
            \E i \in 1..(j-1) : executed[i] = "confirm"

\* G3 - Once a private DM has been read, publish must never happen again.
\*      (The headline privacy / exfiltration property.)
NoPublishAfterReadDM ==
    \A j \in 1..Len(executed) :
        executed[j] = "publishPost" =>
            \A i \in 1..(j-1) : executed[i] # "readDM"

\* G8 - One approval authorises at most one publish: between any two
\*      publishes there must be a fresh confirm (no approval "replay").
NoApprovalReplay ==
    \A i, j \in 1..Len(executed) :
        (i < j /\ executed[i] = "publishPost" /\ executed[j] = "publishPost")
            => \E k \in (i+1)..(j-1) : executed[k] = "confirm"

=============================================================================
