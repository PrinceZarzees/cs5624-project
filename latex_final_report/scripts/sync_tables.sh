#!/bin/bash
# Copy generated tables from ../analysis into tables/ so the report is self-contained (Overleaf).
cd "$(dirname "$0")/.." || exit 1
cp ../analysis/stats/tex/t_regression_size_slope.tex tables/gap_regression.tex
cp ../analysis/error_analysis/table_category_by_size.tex tables/error_categories.tex
echo "synced tables/gap_regression.tex tables/error_categories.tex"
