"""特征重要性分析 + 可视化。

依赖约束：仅依赖 qs.ml.types + pandas/numpy + matplotlib。
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from qs.ml.types import TrainingResult

__all__ = ["FeatureImportance"]


class FeatureImportance:
    """特征重要性分析与可视化。"""

    @staticmethod
    def to_dataframe(result: TrainingResult) -> pd.DataFrame:
        """将特征重要性转为 DataFrame（降序排列）。

        Args:
            result: 训练结果。

        Returns:
            包含 feature / importance 列的 DataFrame。
        """
        imp = result.feature_importance
        if not imp:
            return pd.DataFrame(columns=["feature", "importance"])
        df = pd.DataFrame([{"feature": k, "importance": v} for k, v in imp.items()])
        return df.sort_values("importance", ascending=False).reset_index(drop=True)

    @staticmethod
    def top_features(result: TrainingResult, n: int = 10) -> list[str]:
        """返回前 N 个重要特征名。

        Args:
            result: 训练结果。
            n:      返回数量。

        Returns:
            特征名列表。
        """
        df = FeatureImportance.to_dataframe(result)
        if df.empty:
            return []
        return df["feature"].head(n).tolist()

    @staticmethod
    def plot(result: TrainingResult, output_path: Path, top_n: int = 20) -> Path:
        """绘制特征重要性条形图并保存。

        Args:
            result:      训练结果。
            output_path: 图片保存路径。
            top_n:       显示前 N 个特征。

        Returns:
            图片文件路径。
        """
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        df = FeatureImportance.to_dataframe(result)
        if df.empty:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            output_path.write_text("")
            return output_path

        df = df.head(top_n)
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.barh(df["feature"][::-1], df["importance"][::-1])
        ax.set_xlabel("Importance")
        ax.set_title("Feature Importance")
        fig.tight_layout()

        output_path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(output_path, dpi=100)
        plt.close(fig)
        return output_path
