"""Helper functions for the post-clustering analysis (notebook 06)."""

from itertools import combinations

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from IPython.display import display
from scipy import stats


# ============================================================
# DATA PREPARATION
# ============================================================

def prep_clusters(df, prefix, keep):
    """Drop cluster-probability columns and prefix all other columns except `keep`."""
    df = df.drop(columns=[c for c in df.columns if "prob" in c])
    return df.rename(columns={c: f"{prefix}{c}" for c in df.columns if c not in keep})


# ============================================================
# DESCRIPTIVE TABLES
# ============================================================

def means_by_group(df, vars_, group_col, total="all", total_df=None):
    """Mean of `vars_` per group of `group_col`, plus a `total` row over all observations.

    `total_df` lets the total row be computed on a different frame than the groups
    (e.g. one row per household, while groups are deduplicated per household x cluster).
    """
    total_df = df if total_df is None else total_df
    out = df.groupby(group_col)[vars_].mean()
    out.loc[total] = total_df[vars_].mean()
    return out


def mean_by_cluster(df, var, min_n=10):
    """Mean of `var` by individual cluster x household cluster.

    `df` needs the columns `ind_cluster`, `hh_cluster` and `var`.
    Groups with fewer than `min_n` non-missing observations are set to NaN.
    """
    pivot_args = dict(values=var, index="ind_cluster", columns="hh_cluster", margins=True, margins_name="all")
    means = df.pivot_table(aggfunc="mean", **pivot_args)
    counts = df.pivot_table(aggfunc="count", **pivot_args)

    result = means.where(counts >= min_n).round(2)
    result.index.name = "individual cluster"
    result.columns.name = "household cluster"
    return result


# ============================================================
# STATISTICAL TESTS
# ============================================================

def anova_by_group(df, vars_, group_col):
    """One-way ANOVA per variable: are the means equal across all groups?

    - Null hypothesis: all group means are equal.
    - Alternative hypothesis: at least one group mean differs from the others.

    This is a single global (omnibus) test across all groups. A significant result
    does not tell you whether all groups differ from each other or whether just one
    group is an outlier -- use `ttest_heatmap` for the pairwise comparisons.
    """
    rows = []
    for var in vars_:
        data = df[[group_col, var]].dropna()
        groups = [g[var] for _, g in data.groupby(group_col)]
        f_stat, p_value = stats.f_oneway(*groups)
        rows.append({
            "variable": var,
            "n": len(data),
            "n_groups": len(groups),
            "F": round(f_stat, 2),
            "p_value": round(p_value, 4),
            "significant_5pct": p_value < 0.05,
        })
    return pd.DataFrame(rows).set_index("variable")


def ttest_heatmap(df, var, group_col):
    """Two-tailed Welch t-test for every pair of groups: are the two means equal?

    Heatmap cell (row, col) = mean(row) - mean(col), with stars: * p<.05, ** p<.01, *** p<.001
    """
    data = df[[group_col, var]].dropna()
    groups = sorted(data[group_col].unique())
    diff = pd.DataFrame(np.nan, index=groups, columns=groups)
    annot = pd.DataFrame("", index=groups, columns=groups)

    for a, b in combinations(groups, 2):
        x, y = data.loc[data[group_col] == a, var], data.loc[data[group_col] == b, var]
        p = stats.ttest_ind(x, y, equal_var=False).pvalue
        star = "***" if p < 0.001 else "**" if p < 0.01 else "*" if p < 0.05 else ""
        d = x.mean() - y.mean()
        diff.loc[a, b], diff.loc[b, a] = d, -d
        annot.loc[a, b], annot.loc[b, a] = f"{d:+.2f}{star}", f"{-d:+.2f}{star}"

    sns.heatmap(diff, annot=annot, fmt="", cmap="RdBu_r", center=0, linewidths=0.5)
    plt.title(f"{var}: pairwise mean differences (row − column)")
    plt.show()


def test_differences(df, vars_, group_cols):
    """For each grouping column: ANOVA table for all `vars_`, then one t-test heatmap per variable."""
    for group_col in group_cols:
        print(f"ANOVA by {group_col}")
        display(anova_by_group(df, vars_, group_col))
        for var in vars_:
            ttest_heatmap(df, var, group_col)
