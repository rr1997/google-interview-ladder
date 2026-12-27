"""Tiny LeetCode Discuss GraphQL client (public data, no login), with polite retries."""
import json
import time
import urllib.error
import urllib.request

URL = "https://leetcode.com/graphql/"
HEADERS = {"content-type": "application/json", "referer": "https://leetcode.com/discuss/",
           "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) "
                         "Chrome/142.0 Safari/537.36"}
LIST_Q = ("query discussPostItems($orderBy: ArticleOrderByEnum, $keywords: [String]!, $tagSlugs: [String!], "
          "$skip: Int, $first: Int) { ugcArticleDiscussionArticles(orderBy: $orderBy, keywords: $keywords, "
          "tagSlugs: $tagSlugs, skip: $skip, first: $first) { totalNum pageInfo { hasNextPage } edges { node { "
          "title topicId createdAt hitCount tags { slug } } } } }")
DETAIL_Q = "query discussPostDetail($topicId: ID!) { ugcArticleDiscussionArticle(topicId: $topicId) { content } }"


def gql(query, variables, op, tries=6):
    body = json.dumps({"query": query, "variables": variables, "operationName": op}).encode()
    for attempt in range(tries):
        try:
            req = urllib.request.Request(URL, data=body, headers=HEADERS, method="POST")
            with urllib.request.urlopen(req, timeout=30) as r:
                j = json.load(r)
            if j.get("errors"):
                raise RuntimeError(str(j["errors"])[:300])
            return j["data"]
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                time.sleep(3 * (attempt + 1))
                continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(3 * (attempt + 1))
    raise RuntimeError(f"gave up after {tries} tries")


def page(keywords, tags, skip, first=50):
    return gql(LIST_Q, {"orderBy": "MOST_RECENT", "keywords": keywords, "tagSlugs": tags, "skip": skip,
                        "first": first}, "discussPostItems")["ugcArticleDiscussionArticles"]


def content(topic_id):
    a = gql(DETAIL_Q, {"topicId": str(topic_id)}, "discussPostDetail")["ugcArticleDiscussionArticle"]
    return a["content"] if a else None
