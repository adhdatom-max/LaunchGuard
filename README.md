# LaunchGuard

**Proof of Rug Making. Not Rug Pulling.**

**Know the developer behind the token.**

[Live demo](https://launchguard.vip) · Built by **ArtemisInk** for the **CoinGecko Long Tail Hackathon 2026**, Analytics, Data & Media.

LaunchGuard is an educational Solana token research tool. Search a token by mint, name, symbol, or a reported developer wallet, then follow the wallet to a profile of other tokens attributed to it. Profiles describe observable patterns rather than assign scam labels or investment-risk scores.

## What it does

- **Token discovery:** CoinGecko / GeckoTerminal pool data provides a growing catalogue of Solana tokens and pool observations.
- **Developer enrichment:** Jupiter Tokens API enriches token records in batches with reported developer addresses, images, and launch metadata. CoinGecko token-info data may also report developer addresses.
- **Wallet profiles:** Distinct token mints sharing a reported developer wallet appear together, along with earliest observed pool timestamps and gaps.
- **Descriptive categories:** Frequent, Repeat, Rapid, Multiple and One Observed Launch are evidence-based labels using the indexed records, not claims about intent or fraud.
- **Evidence disclosure:** The source of the reported developer address is shown when available; conflicting provider reports should not be silently treated as verified on-chain identity.

## Data interpretation

A **reported developer wallet** is an address returned by CoinGecko or Jupiter, **not** an independently verified creation-transaction signer. The **earliest observed pool time** is **not** necessarily a token mint or deployment time. Time gaps compare those observed pool times. The indexed catalogue is incomplete and changes over time; a count of one observed launch does not establish that a wallet has never launched others.

**No wallet connection, trading, automated execution, blacklist, accusation, or investment recommendation.**

## How CoinGecko is used

CoinGecko's on-chain API is the primary discovery source. The collector indexes Solana pool and token identifiers, pool creation timestamps, liquidity, volume and other available market observations. A persistent SQLite catalogue deduplicates token mints and caches observations. The collector enforces a daily request ceiling of 5,000 calls. Jupiter supplements this catalogue with reported developer addresses and metadata; it does not replace CoinGecko discovery.

## How Solana is used

Solana token mint addresses are the canonical identifiers linking pool observations, token metadata and reported developer wallets. The application groups distinct mints by reported wallet and compares observed pool timestamps to expose repeat and rapid activity. This is read-only analysis of provider-sourced Solana on-chain data, not a transaction execution service or independent verification of every mint transaction.

## Architecture

```text
CoinGecko API / GeckoTerminal pool discovery
                    |
                    v
           SQLite token catalogue
                    |
             Jupiter Tokens API
             up to 100 mints/batch
                    |
                    v
           Developer attribution
                    |
                    v
    LaunchGuard wallet history + labels
                    |
                    v
           Read-only web explorer
```

The deployed Kit 16 configuration uses a **5,000-per-day CoinGecko request ceiling** enforced by the collector and a separate Jupiter enrichment service. The Jupiter batch size is 100 mints. These are application-level settings, not a guarantee of any provider's quota or service availability.

## Built from 1 December 2026

LaunchGuard began as a Solana launch-activity prototype. The hackathon build from **1 December 2026 onward** introduced the CoinGecko long-tail catalogue, CoinGecko-powered discovery, Jupiter batch developer enrichment, creator profile integration, and pool-timestamp behaviour views. This new integration and analysis is the hackathon submission; it is not a claim that all earlier LaunchGuard code was written during the event.

## Source and deployment

The production instance currently runs on a private server; the sanitised hackathon application source is published in [src/](src/). Production credentials, databases and deployment-specific configuration are excluded. Do **not** publish the production SQLite database, API keys, `.env`, `.jupiter-key`, service credentials, or copied third-party image collections.

A typical deployment requires Python 3, a writable SQLite database, a CoinGecko Pro API key available to the collector as `COINGECKO_API_KEY`, and a Jupiter API key held in a private server-side file. API calls are made server-side. The frontend does not need an API key.

## Credits

Independent project by **ArtemisInk**. Token discovery powered by **[CoinGecko](https://www.coingecko.com/en/api)** and **[GeckoTerminal](https://www.geckoterminal.com/)**; metadata and reported developer information enriched with **[Jupiter](https://dev.jup.ag/)**. Thanks to both teams for making open-ended Solana research possible.

LaunchGuard is independent and is **not endorsed by CoinGecko or Jupiter**. Their names, marks, data, third-party token images, API terms and licences remain theirs.

See [ACKNOWLEDGEMENTS.md](ACKNOWLEDGEMENTS.md), [LICENSE](LICENSE), and [SECURITY.md](SECURITY.md).

## License

The original code authored for LaunchGuard is MIT-licensed. See [LICENSE](LICENSE). This does **not** license third-party datasets, provider APIs or assets.
