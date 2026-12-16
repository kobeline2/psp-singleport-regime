% rv50_surface_speed_classes.m -- surface speed maps of the measured flow patterns and an ESTIMATED
% friction-velocity class map, inflow R0001-R0012 (review 2026-12-15, sediment-oriented addendum).
% Input : H:\local\derived\qc\review_20261215\<run>_blocks10.mat (rv10_extract_blocks.m)
% Output: out\fig_exp_speed_classes.png, out\exp_speed_classes.csv
%
% Assumption (not a measurement): u*_est = sqrt(cfEff) * |V_surface|, cfEff = 0.009.
%   cfEff is the median of tau_b / (rho |V_surface|^2) in the existing CFD snapshots
%   (out\cfd_bed_shear_summary.csv, 0.0087-0.0094; medium discharge, k-omega SST, Spalding walls).
%   It ignores the vertical velocity profile under the jet and any change of cf with discharge.
% The experiment is fixed-bed without sediment: the classes show hydraulic conditions only.

here = fileparts(mfilename('fullpath'));
outDir = fullfile(here, 'out');
blkDir = 'H:\local\derived\qc\review_20261215';
cfEff = 0.009;
edges = [0 1 2 4 Inf];                           % u* classes [mm/s]
runs = "R" + compose("%04d", 1:12);
level = repelem(["low" "medium" "high"], 4);

% ---- table: all runs, shallow stage (h < 45 mm) and deep stage (h >= 75 mm)
T = table();
for i = 1:numel(runs)
    s = load(fullfile(blkDir, runs(i) + "_blocks10.mat"));
    for st = ["shallow" "deep"]
        if st == "shallow", sel = s.hB < 0.045; else, sel = s.hB >= 0.075; end
        sp = hypot(mean(s.U(:, :, sel), 3, 'omitnan'), mean(s.V(:, :, sel), 3, 'omitnan'));
        us = sqrt(cfEff) * sp(isfinite(sp)) * 1000;
        f = histcounts(us, edges) / numel(us);
        T = [T; table(runs(i), level(i), st, nnz(sel), median(sp(:), 'omitnan') * 100, ...
            f(1), f(2), f(3), f(4), 'VariableNames', {'run_id', 'level', 'stage', 'n_blocks', ...
            'speed_median_cm_s', 'area_ustar_lt1', 'area_ustar_1to2', 'area_ustar_2to4', 'area_ustar_gt4'})]; %#ok<AGROW>
    end
end
writetable(T, fullfile(outDir, 'exp_speed_classes.csv'));
disp(T);

% ---- figure: measured patterns (rows: surface speed, estimated u* class)
P = struct('run', {"R0011", "R0011", "R0006", "R0001", "R0002"}, ...
    'sel', {@(s) s.tB >= 60 & s.tB <= 130, @(s) s.hB >= 0.075, @(s) s.hB >= 0.075, @(s) s.hB >= 0.075, @(s) s.hB >= 0.075}, ...
    'ttl', {"R0011 high，60–130 s（二渦）", "R0011 high，h ≥ 75 mm（単一渦）", "R0006 medium，h ≥ 75 mm（単一渦）", ...
            "R0001 low，h ≥ 75 mm（単一渦）", "R0002 low，h ≥ 75 mm（単一渦にならない）"});
cls = [0.29 0.42 0.69; 0.66 0.77 0.91; 0.96 0.84 0.55; 0.82 0.38 0.24];
fig = figure('Visible', 'off', 'Position', [50 50 1750 720], 'Color', 'w');
tl = tiledlayout(fig, 2, numel(P), 'TileSpacing', 'compact', 'Padding', 'compact');
for k = 1:numel(P)
    s = load(fullfile(blkDir, P(k).run + "_blocks10.mat"));
    sel = P(k).sel(s);
    u = mean(s.U(:, :, sel), 3, 'omitnan');  v = mean(s.V(:, :, sel), 3, 'omitnan');
    sp = hypot(u, v);
    ax = nexttile(tl, k);
    pcolor(ax, s.x, s.y, sp * 100);  shading(ax, 'flat');  hold(ax, 'on');
    u0 = u;  v0 = v;  u0(~isfinite(u0)) = 0;  v0(~isfinite(v0)) = 0;
    hs = streamslice(ax, s.x, s.y, u0, v0, 1.5);  set(hs, 'Color', 'w', 'LineWidth', 0.5);
    clim(ax, [0 6]);  colormap(ax, parula);
    title(ax, {P(k).ttl, sprintf('水深 %.0f–%.0f mm', min(s.hB(sel)) * 1000, max(s.hB(sel)) * 1000)}, 'FontSize', 9);
    iFormat(ax);
    if k == numel(P), cb = colorbar(ax);  cb.Label.String = '水面の流速 [cm/s]'; end

    ax = nexttile(tl, numel(P) + k);
    c = discretize(sqrt(cfEff) * sp * 1000, edges);
    pcolor(ax, s.x, s.y, c);  shading(ax, 'flat');
    colormap(ax, cls);  clim(ax, [0.5 4.5]);
    title(ax, '推定した摩擦速度 u* の区分', 'FontSize', 9);
    iFormat(ax);
    if k == numel(P)
        cb = colorbar(ax, 'Ticks', 1:4, 'TickLabels', {'< 1', '1–2', '2–4', '> 4'});  cb.Label.String = 'u* [mm/s]（推定）';
    end
end
title(tl, '実験（固定床，土砂なし）の水面流速と，そこから推定した底面の水理条件．堆砂の実測・予測ではない', 'FontSize', 11);
exportgraphics(fig, fullfile(outDir, 'fig_exp_speed_classes.png'), 'Resolution', 160);
close(fig);

function iFormat(ax)
% Image orientation (PIV y downward = top view), port at x = 0.
axis(ax, 'equal');  set(ax, 'YDir', 'reverse');  xlim(ax, [0 2.952]);  ylim(ax, [0 1.962]);
xlabel(ax, 'x [m]');  ylabel(ax, 'y [m]');  set(ax, 'Layer', 'top', 'FontSize', 8);
end
