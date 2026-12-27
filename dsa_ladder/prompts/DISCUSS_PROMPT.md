You are extracting coding-interview questions from LeetCode Discuss posts about Google L4/L5 software-engineer interviews.

INPUT FILE: <repo>/dsa_ladder/out/discuss/batch_{NN}.jsonl
One JSON object per line: {"id", "date", "level", "title", "hints", "text"}.
"hints" = LeetCode slugs already detected from links or "LC 123" mentions in that post (may be empty).
Read the WHOLE file with the view tool using view_range in chunks of ~12 lines (lines can be long). Do not skip posts.

TASK: For EVERY post, list each distinct coding / DSA question the author says was asked in a Google interview round
(phone screen, onsite/virtual onsite, OA). Include coding questions from any round, including follow-ups as part of
the same question. SKIP: behavioural/Googleyness questions, system design (HLD/LLD) rounds, recruiter/process/compensation
info, generic advice, and problems the author only practised. If a post has no concrete coding question, output it
with an empty list.

For each question output an object:
- "q": one sentence, max 30 words, in your own words: the problem plus any follow-up mentioned. No long quotes.
- "lc": the LeetCode slug (e.g. "number-of-islands") ONLY if the post names/links that exact problem or the question is
  essentially the same problem (same input/output). Otherwise null. Use only slugs you are confident exist.
  Use "hints" when they clearly refer to this question.
- "similar": if "lc" is null, the slug of the closest real LeetCode problem to practise for it (null if nothing is close).
- "pattern": main technique, exactly one code:
  P01 Arrays & Hashing | P02 Two Pointers | P03 Sliding Window | P04 Prefix Sum | P05 Strings/Matrix/Simulation |
  P06 Stack & Monotonic Stack | P07 Binary Search | P08 Linked List | P09 Trees | P10 Heap/Priority Queue |
  P11 Intervals & Sweep Line | P12 Greedy | P13 Backtracking | P14 Tries | P15 Graphs BFS/DFS & Grids | P16 Union-Find |
  P17 Topological Sort | P18 Shortest Paths & Advanced Graphs | P19 DP 1-D | P20 DP 2-D/Strings/Knapsack |
  P21 DP Advanced (bitmask/interval/tree/digit) | P22 Design & OOP (implement a class/API) |
  P23 Math/Geometry/Game Theory | P24 Bit Manipulation | P25 Advanced DS & String Algorithms (segment tree, BIT,
  ordered set, KMP, rolling hash)
- "difficulty": "E", "M" or "H" (LeetCode scale).
- "round": "phone", "onsite", "oa" or "other".

OUTPUT: write a JSON array to <repo>/dsa_ladder/out/discuss/result_{NN}.json with exactly one object per
input post, in input order: {"id": <id exactly as in input>, "questions": [ ... ]}.
Write it with a small python3 script or the create tool, then validate:
python3 -c "import json;d=json.load(open('<repo>/dsa_ladder/out/discuss/result_{NN}.json'));print(len(d))"
The printed count must equal the number of lines in the batch file (wc -l).
Rules: no internet or browser use; do not modify any other file. Final reply: just "posts=<n> questions=<m>".
