# Third-party data and tools

## Data in this repository

| File | Source | Licence |
|---|---|---|
| `dsa_ladder/data/zerotrac_ratings.json` | [zerotrac/leetcode_problem_rating](https://github.com/zerotrac/leetcode_problem_rating) (contest ratings) | MIT, Copyright (c) 2021 Shuxin Chen |
| `dsa_ladder/data/neetcode_site.json` | [neetcode-gh/leetcode](https://github.com/neetcode-gh/leetcode) (`.problemSiteData.json`, roadmap patterns) | MIT, Copyright (c) 2022 neetcode-gh |
| `dsa_ladder/data/lc_problems_meta.json` | LeetCode's public problem list API: number, title, difficulty, acceptance rate, topic tags, Premium flag | Facts about LeetCode problems; LeetCode's problems belong to LeetCode |
| `dsa_ladder/out/discuss_questions.json`, `sysdesign/data/questions.json`, `topics.json`, `plan.json` | Questions people reported on [LeetCode Discuss](https://leetcode.com/discuss/), each summarised in a line or two with a link to its post | The posts belong to their authors; only short paraphrases and post ids are kept here |

The two MIT datasets above are used under this licence:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
> documentation files (the "Software"), to deal in the Software without restriction, including without limitation the
> rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and to permit
> persons to whom the Software is furnished to do so, subject to the following conditions:
>
> The above copyright notice and this permission notice shall be included in all copies or substantial portions of the
> Software.
>
> THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE
> WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR
> COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR
> OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.

## Data that is downloaded, not stored here

| What | Source | How to get it |
|---|---|---|
| Google company lists (`gh_*.csv`) | [liquidslr/leetcode-company-wise-problems](https://github.com/liquidslr/leetcode-company-wise-problems) (no licence, so not copied here) | `python3 scripts/fetch_data.py csv` |
| Full texts of Google interview posts | LeetCode Discuss | `python3 scripts/fetch_data.py posts`, or one post: `fetch_data.py post ID` |
| Full texts of design and AI interview posts | LeetCode Discuss | `python3 sysdesign/collect.py` and `python3 sysdesign/collect_ml.py` |

## Tools installed by `scripts/setup.sh`

| Tool | Licence | Use |
|---|---|---|
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | Apache-2.0 | Runs the voice model (downloaded release) |
| [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) | Apache-2.0 | The voice (downloaded model) |
| [espeak-ng](https://github.com/espeak-ng/espeak-ng) | GPL-3.0 | Pronunciation of rare words (Homebrew) |
| [D2](https://d2lang.com) | MPL-2.0 | Diagrams on the live board (Homebrew) |
| [Poppler](https://poppler.freedesktop.org) | GPL-2.0 | PDF previews and page numbers (Homebrew) |
