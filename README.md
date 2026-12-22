# logseq2-plugins

Which plugins of the Logseq marketplace work with Logseq 2, the version with DB graphs?

**[See the list](https://jesusborobia3.github.io/logseq2-plugins/)**. You can paste the names of your plugins to check them all at once.

Select **Released in the last 12 months** to show plugins whose latest release falls between the same date last year and the page’s update date, inclusive. Plugins without a release date are hidden while the filter is on.

The marketplace lets authors declare `supportsDB`, and the app shows it as an icon. On 19 December 2026, 162 of 664 plugins declared that they support DB graphs and 58 that they do not. The other 444 said nothing, and this project reads their published code to find out more.

| Result | Meaning |
|---|---|
| Author says yes / no | What the marketplace declares |
| Uses removed features | The author says nothing and the code uses something DB graphs do not have. At least that part will not work |
| Not declared, but checks for DB graphs | The code has a branch for DB graphs. Sometimes it is only a message saying they are not supported, and the row says so |
| Not declared, nothing found | Nothing from the list below. **It does not mean that the plugin works** |
| Theme, not declared | Themes are CSS, which is not checked |

## How it works

Once a week, `l2p/collect.py` downloads the latest release of each plugin and searches its JavaScript. No plugin is run. It looks for:

- **Attributes that DB graphs do not store**: `:block/marker`, `:block/journal?`, `:block/properties`, `:block/original-name` and [others](l2p/rules.py). A Datalog query that filters by one of them finds nothing, and Logseq shows no error.
- **Methods that Logseq 2 no longer offers**: templates (`App.insertTemplate` and similar), `Git.execCommand` and pages by namespace. The SDK answers with `Not existed method`.

The two lists come from the Logseq source: the [schema of DB graphs](https://github.com/logseq/logseq/blob/2.0.4/deps/db/src/logseq/db/frontend/schema.cljs) and the [functions exported to plugins](https://github.com/logseq/logseq/blob/2.0.4/src/main/logseq/api.cljs). Each weekly run compares them with the latest Logseq release and stops if one of the names is back.

`:block/content` is a special case. Logseq rewrites it to `:block/title` in `customQuery` but not in `datascriptQuery`, so it only counts in plugins that use the second.

## How good is the signal?

The authors' own answers are a way to check it. The code of 20 of the 58 plugins marked as not supported uses a removed feature and has no branch for DB graphs. Among the 162 marked as supported, it is 7.

So a match is a strong hint, but most incompatible plugins have none. The search does not see:

- plugins that depend on the HTML or CSS of the old app
- plugins that read or write the Markdown files
- code that expects properties with their old names
- queries built in pieces at run time

## Run it

Python 3.10 or later, without dependencies. `GH_TOKEN` avoids the GitHub rate limit.

```sh
python3 -m l2p.upstream        # are the rules true in the latest Logseq?
python3 -m l2p.collect data    # about 2 minutes
python3 -m l2p.site data site
python3 -m unittest
```

If you are the author of a plugin and your row is wrong, open an issue. Declaring `supportsDB` in the [marketplace manifest](https://github.com/logseq/marketplace#how-to-submit-your-plugin) also fixes it, because what you declare goes first.

The code was written by an AI agent. MIT licence. Not affiliated with Logseq.
