# When an author hint helps · 创新性分析

优先权参照日期为 [2024-01-01](https://pubmed.ncbi.nlm.nih.gov/?term=ASySD+AND+2023%5Bdp%5D)。This teaching exercise uses a fixed literature cutoff and a single published abstract for context. It makes no priority claim.

## 相关工作

### W1　[Hair et al. · The Automated Systematic Search Deduplicator (ASySD)](https://doi.org/10.1186/s12915-023-01686-z)

2023-09-07 · p. 1 Abstract · 早期工作

ASySD automates citation deduplication in systematic searches.

**共同点**　Both tasks involve identifying publications from bibliographic clues.

**区别**　Deduplication groups records. Our lookup exercise scores a single predicted target for each query.

## 贡献判断

### C1　收窄 · An author filter makes title lookup more accurate.

**依据**　W1, QTitle, QAuthor, QDiff, E1, E2

Popular titles always have valid hints in this fixture. The result can depend on query frequency and hint quality.

**可保留的表述**　On the synthetic query mix, the author filter returns more correct titles.

**区分实验**　Keep the matches fixed and weight titles equally, then vary hint reliability at fixed frequencies on fresh material.

## 原文证据

- E1　draft · L17　The most frequently requested titles contribute multiple correlated attempts.
- E2　draft · L18　The hints were assigned by design. Their reliability varies with title frequency.
