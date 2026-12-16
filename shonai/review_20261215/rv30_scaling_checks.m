% rv30_scaling_checks.m -- checks on the depth dependence of E and I_unst, inflow R0001-R0012 (review 2026-12-15).
% Input : H:\local\derived\metrics\<run>\frame_metrics.csv (existing, read-only), out\gyre_blocks.csv (rv20)
% Output: out\unst_detrend.csv, out\E_scaling_bins.csv, out\urms_exponent.csv, out\stall_events.csv,
%         out\fig_unst_detrend.png, out\fig_E_scaling.png, out\fig_stall_gyre_high.png
%
% (1) I_unst(B_k) = std(E)/mean(E) within a band contains the slow trend of E. For h < a the port velocity is
%     U_p(h) = Q/(b h), so E ~ U_p(h)^2 falls by continuity alone while the band is crossed.
%     Split:  E = trend (60 s moving mean) + residual.   I_trend = std(trend)/mean(E),  I_res = std(residual)/mean(E).
%     Continuity-only prediction: E_model = c * U_p(h)^2 with U_p(h) = Q/(b*min(h,a)),  I_model = std(E_model)/mean(E_model).
% (2) E normalised by U_p(h)^2 instead of the nominal U_p^2 (5 mm depth bins).
% (3) Exponent n of U_rms ~ Q^n across the 12 runs, per depth bin (nominal Q).
% (4) Depth where the logged water level stalls (minimum of dh/dt, 60 s fit) against the state index SI.

here = fileparts(mfilename('fullpath'));
outDir = fullfile(here, 'out');
metDir = 'H:\local\derived\metrics';
runs = "R" + compose("%04d", 1:12);
level = repelem(["low" "medium" "high"], 4);
Qnom = repelem([0.25 0.50 0.75] * 1e-3, 4);
b = 0.11;  a = 0.055;
bands = ["B1" "B2" "B3" "B4"];
col = [0.00 0.45 0.70; 0.90 0.60 0.00; 0.80 0.25 0.33];
G = readtable(fullfile(outDir, 'gyre_blocks.csv'), 'TextType', 'string');

U = table();  S = table();
hEdges = (30:5:100) / 1000;  hMid = (hEdges(1:end-1) + hEdges(2:end)) / 2;
Enom = NaN(12, numel(hMid));  Eeff = Enom;  Ur = Enom;
for i = 1:12
    fm = readtable(fullfile(metDir, runs(i), 'frame_metrics.csv'), 'TextType', 'string');
    t = fm.time_s;  E = fm.E;
    dt = median(diff(t));
    w60 = max(3, round(60 / dt));
    h = smoothdata(fm.depth_m, 'movmean', w60);            % 1 mm logger steps -> smooth depth
    UpH = Qnom(i) ./ (b * min(h, a));
    UpNom = Qnom(i) / (b * a);
    trend = smoothdata(E, 'movmean', w60);
    for k = 1:4
        sel = fm.band_id == bands(k);
        if nnz(sel) < 50, continue; end
        m = mean(E(sel));
        c = (UpH(sel).^2) \ E(sel);
        Emod = c * UpH(sel).^2;
        U = [U; table(runs(i), level(i), bands(k), nnz(sel), std(E(sel)) / m, std(trend(sel)) / m, ...
            std(E(sel) - trend(sel)) / m, std(Emod) / mean(Emod), ...
            'VariableNames', {'run_id', 'level', 'band', 'n', 'I_unst', 'I_trend', 'I_res', 'I_model'})]; %#ok<AGROW>
    end
    for j = 1:numel(hMid)
        sel = h >= hEdges(j) & h < hEdges(j + 1);
        if nnz(sel) < 20, continue; end
        Enom(i, j) = mean(E(sel)) / UpNom^2;
        Eeff(i, j) = mean(E(sel) ./ UpH(sel).^2);
        Ur(i, j) = sqrt(mean(E(sel)));
    end
    % stall of the logged level: minimum slope of a 60 s linear fit, between 35 and 60 mm
    slope = NaN(size(t));
    for n = 1:20:numel(t)
        w = abs(t - t(n)) <= 30;
        p = polyfit(t(w), fm.depth_m(w), 1);
        slope(n) = p(1);
    end
    ok = isfinite(slope) & h > 0.035 & h < 0.060;
    [smin, im] = min(slope + 1e9 * ~ok);
    g = G(G.run_id == runs(i), :);
    gsel = g.h_mm > 38 & g.h_mm < 52;
    [~, ig] = max(abs(gradient(g.SI(gsel), g.t_s(gsel))));
    gs = g(gsel, :);
    S = [S; table(runs(i), level(i), t(im), h(im) * 1000, smin / (Qnom(i) / 5.7918), gs.t_s(ig), gs.h_mm(ig), ...
        'VariableNames', {'run_id', 'level', 't_stall_s', 'h_stall_mm', 'slope_over_nominal', ...
        't_maxdSI_s', 'h_maxdSI_mm'})]; %#ok<AGROW>
end
writetable(U, fullfile(outDir, 'unst_detrend.csv'));
writetable(S, fullfile(outDir, 'stall_events.csv'));
disp(S);

% level means of the I_unst split
fprintf('\nI_unst split, mean over 4 runs (I_unst / I_trend / I_res / I_model)\n');
for lv = ["low" "medium" "high"]
    for k = 1:4
        s = U(U.level == lv & U.band == bands(k), :);
        fprintf('%-6s %s  %.3f  %.3f  %.3f  %.3f\n', lv, bands(k), mean(s.I_unst), mean(s.I_trend), mean(s.I_res), mean(s.I_model));
    end
end

% E scaling table and exponent
T = table();  X = table();  lv3 = ["low" "medium" "high"];
for j = 1:numel(hMid)
    for L = 1:3
        r = (L - 1) * 4 + (1:4);
        T = [T; table(hMid(j) * 1000, lv3(L), mean(Enom(r, j), 'omitnan'), mean(Eeff(r, j), 'omitnan'), ...
            mean(Ur(r, j), 'omitnan'), 'VariableNames', {'h_mm', 'level', 'E_over_UpNom2', 'E_over_UpH2', 'Urms_m_s'})]; %#ok<AGROW>
    end
    okr = isfinite(Ur(:, j));
    p = polyfit(log(Qnom(okr))', log(Ur(okr, j)), 1);
    X = [X; table(hMid(j) * 1000, p(1), 'VariableNames', {'h_mm', 'exponent_n'})]; %#ok<AGROW>
end
writetable(T, fullfile(outDir, 'E_scaling_bins.csv'));
writetable(X, fullfile(outDir, 'urms_exponent.csv'));
disp(X);  disp(T);

% ---- figure: I_unst split
fig = figure('Color', 'w', 'Position', [50 50 1000 380], 'Visible', 'off');
tl = tiledlayout(fig, 1, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
lv = ["low" "medium" "high"];
for L = 1:3
    ax = nexttile(tl);
    M = NaN(4, 3);
    for k = 1:4
        s = U(U.level == lv(L) & U.band == bands(k), :);
        M(k, :) = [mean(s.I_unst) mean(s.I_res) mean(s.I_model)];
    end
    hb = bar(ax, M);
    hb(1).FaceColor = [0.35 0.35 0.35];  hb(2).FaceColor = col(L, :);  hb(3).FaceColor = [0.85 0.85 0.85];
    set(ax, 'XTickLabel', bands);  ylim(ax, [0 0.5]);  grid(ax, 'on');
    title(ax, sprintf('%s (%.2f L/s)', lv(L), 0.25 * L));
    if L == 1, ylabel(ax, '変動係数（標準偏差／平均）'); end
    if L == 3, legend(ax, {'I_{unst}（現在の定義）', '60 s 平均を引いた残り', 'U_p(h)^2 の変化だけ'}, 'Location', 'northeast'); end
end
title(tl, '水深帯の中の E の変動：系統的な変化と短い変動の分離（各流量 4 ケースの平均）');
exportgraphics(fig, fullfile(outDir, 'fig_unst_detrend.png'), 'Resolution', 200);

% ---- figure: E scaling
fig = figure('Color', 'w', 'Position', [50 50 900 380], 'Visible', 'off');
tl = tiledlayout(fig, 1, 2, 'TileSpacing', 'compact', 'Padding', 'compact');
ax1 = nexttile(tl);  hold(ax1, 'on');  ax2 = nexttile(tl);  hold(ax2, 'on');
for i = 1:12
    L = ceil(i / 4);
    plot(ax1, hMid * 1000, Enom(i, :), '-o', 'Color', col(L, :), 'MarkerSize', 3);
    hh(L) = plot(ax2, hMid * 1000, Eeff(i, :), '-o', 'Color', col(L, :), 'MarkerSize', 3); %#ok<SAGROW>
end
set([ax1 ax2], 'YScale', 'log');  grid(ax1, 'on');  grid(ax2, 'on');
xline(ax1, 55, 'k:');  xline(ax2, 55, 'k:');  ylim(ax1, [0.02 1]);  ylim(ax2, [0.02 1]);
xlabel(ax1, '水深 h [mm]');  xlabel(ax2, '水深 h [mm]');
ylabel(ax1, 'E / U_p^2（U_p = Q/(ab)，一定）');  ylabel(ax2, 'E / U_p(h)^2（U_p(h) = Q/(b·min(h, a))）');
title(ax1, '現在の正規化');  title(ax2, '水深に応じたポート流速で正規化');
legend(ax2, hh, {'low', 'medium', 'high'}, 'Location', 'northeast');
exportgraphics(fig, fullfile(outDir, 'fig_E_scaling.png'), 'Resolution', 200);

% ---- figure: level stall against gyre state, high runs
fig = figure('Color', 'w', 'Position', [50 50 1000 560], 'Visible', 'off');
tl = tiledlayout(fig, 3, 1, 'TileSpacing', 'compact', 'Padding', 'compact');
ax1 = nexttile(tl);  hold(ax1, 'on');  ax2 = nexttile(tl);  hold(ax2, 'on');  ax3 = nexttile(tl);  hold(ax3, 'on');
for i = 9:12
    g = G(G.run_id == runs(i), :);
    dhdt = gradient(smoothdata(g.h_mm, 'movmean', 5), g.t_s) * 60;      % mm/min, 50 s smoothing
    plot(ax1, g.t_s, dhdt, '-', 'LineWidth', 1.2, 'DisplayName', runs(i));
    plot(ax2, g.t_s, g.SI, '-', 'LineWidth', 1.2);
    plot(ax3, g.t_s, g.Urms_m_s * 100, '-', 'LineWidth', 1.2);
end
yline(ax1, 0.75e-3 / 5.7918 * 6e4, 'k--', 'DisplayName', '名目 7.8 mm/min');
ylabel(ax1, '水位計の dh/dt [mm/min]');  ylabel(ax2, '状態指数 SI');  ylabel(ax3, '水面の U_{rms} [cm/s]');
xlabel(ax3, '記録開始からの時間 [s]');  legend(ax1, 'Location', 'eastoutside');
set([ax1 ax2 ax3], 'XLim', [0 400]);  grid(ax1, 'on');  grid(ax2, 'on');  grid(ax3, 'on');
title(tl, 'high 4 ケース：水位計の上昇の鈍りと，水面の流れの変化の時刻');
exportgraphics(fig, fullfile(outDir, 'fig_stall_gyre_high.png'), 'Resolution', 200);
close all
