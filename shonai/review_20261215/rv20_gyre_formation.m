% rv20_gyre_formation.m -- gyre formation and jet deflection, inflow R0001-R0012 (review 2026-12-15).
% Input : H:\local\derived\qc\review_20261215\<run>_blocks10.mat (rv10_extract_blocks.m)
% Output: out\gyre_blocks.csv, out\gyre_runs.csv, out\fig_gyre_formation.png, out\fig_jet_deflection.png
%
% Definitions (same as cfd/shonai notes 11-29 / 11-30, so values can be compared with the CFD):
%   l_s  = < (x - xc) v - (y - yc) u >      surface angular momentum per unit mass [m2/s], basin centre
%   SI   = l_s / < r |V| >                  state index (rotation index), -1..+1
%   PIV y increases downward in the image, so l_s < 0 is counterclockwise as seen from above.
%   Here G = -l_s is used: G > 0 = counterclockwise seen from above (same as the record sheet).
%   Formation (WP1 criterion, scaled by discharge): |G| >= 1.33 q and |SI| >= 0.8 for >= 60 s,
%   q = Q_nominal / b (1.33 q = 60 cm2/s at medium, the value used for the CFD).

here = fileparts(mfilename('fullpath'));
outDir = fullfile(here, 'out');
if ~isfolder(outDir), mkdir(outDir); end
blkDir = 'H:\local\derived\qc\review_20261215';

runs = "R" + compose("%04d", 1:12);
level = repelem(["low" "medium" "high"], 4);
Qnom = repelem([0.25 0.50 0.75] * 1e-3, 4);       % m3/s
b = 0.11;  a = 0.055;  xc = 1.476;  yc = 0.981;
col = struct('low', [0.00 0.45 0.70], 'medium', [0.90 0.60 0.00], 'high', [0.80 0.25 0.33]);

B = table();  R = table();
for i = 1:numel(runs)
    s = load(fullfile(blkDir, runs(i) + "_blocks10.mat"));
    q = Qnom(i) / b;
    nB = numel(s.tB);
    rx = s.x - xc;  ry = s.y - yc;  rr = hypot(rx, ry);
    G = NaN(nB, 1);  SI = G;  Gup = G;  Gdn = G;  Urms = G;  yj06 = G;  yj10 = G;  bh10 = G;  Uc10 = G;
    for k = 1:nB
        u = s.U(:, :, k);  v = s.V(:, :, k);
        ok = isfinite(u) & isfinite(v);
        if nnz(ok) < 0.5 * numel(u), continue; end
        lz = rx .* v - ry .* u;
        G(k) = -mean(lz(ok));
        SI(k) = -mean(lz(ok)) / mean(rr(ok) .* hypot(u(ok), v(ok)));
        up = ok & (s.y < yc);  dn = ok & (s.y > yc);     % image-top half / image-bottom half
        Gup(k) = -mean(lz(up));  Gdn(k) = -mean(lz(dn));
        Urms(k) = sqrt(mean(u(ok).^2 + v(ok).^2));
        [yj06(k), ~, ~] = iJet(s.x, s.y, u, 0.5, 0.7);
        [yj10(k), bh10(k), Uc10(k)] = iJet(s.x, s.y, u, 0.9, 1.1);
    end
    T = table(repmat(runs(i), nB, 1), repmat(level(i), nB, 1), s.tB, s.hB * 1000, G * 1e4, G / q, SI, ...
        Gup * 1e4, Gdn * 1e4, Urms, yj06 - yc, yj10 - yc, bh10, Uc10, ...
        'VariableNames', {'run_id', 'level', 't_s', 'h_mm', 'G_cm2s', 'G_over_q', 'SI', 'Gup_cm2s', 'Gdn_cm2s', ...
        'Urms_m_s', 'dyjet_x06_m', 'dyjet_x10_m', 'bhalf_x10_m', 'Uc_x10_m_s'});
    B = [B; T]; %#ok<AGROW>

    % formation: first block of a >= 60 s stretch with |G| >= 1.33 q and |SI| >= 0.8
    formed = abs(G) >= 1.33 * q & abs(SI) >= 0.8;
    [tForm, hForm] = iFirstStretch(formed, s.tB, s.hB, 60);
    formedLoose = abs(G) >= 1.33 * q & abs(SI) >= 0.6;
    [tFormL, hFormL] = iFirstStretch(formedLoose, s.tB, s.hB, 60);
    deep = s.hB >= 0.075;  first = s.hB < 0.034;
    R = [R; table(runs(i), level(i), mean(SI(first), 'omitnan'), mean(G(first), 'omitnan') / q, ...
        tForm, hForm * 1000, tFormL, hFormL * 1000, mean(SI(deep), 'omitnan'), mean(G(deep), 'omitnan') * 1e4, ...
        mean(G(deep), 'omitnan') / q, mean(Urms(deep), 'omitnan'), ...
        mean(yj10(deep) - yc, 'omitnan'), std(yj10(deep), 'omitnan'), mean(bh10(deep), 'omitnan'), ...
        'VariableNames', {'run_id', 'level', 'SI_start', 'Gq_start', 't_form_s', 'h_form_mm', 't_form_SI06_s', ...
        'h_form_SI06_mm', 'SI_deep', 'G_deep_cm2s', 'Gq_deep', 'Urms_deep', 'dyjet_deep_m', 'yjet_std_deep_m', ...
        'bhalf_deep_m'})]; %#ok<AGROW>
end
writetable(B, fullfile(outDir, 'gyre_blocks.csv'));
writetable(R, fullfile(outDir, 'gyre_runs.csv'));
disp(R);

% ---- figure 1: state index and normalised angular momentum against depth
fig = figure('Color', 'w', 'Position', [50 50 1150 760], 'Visible', 'off');
tl = tiledlayout(fig, 2, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
lv = ["low" "medium" "high"];
for j = 1:3
    ax = nexttile(tl, j);  hold(ax, 'on');
    for i = find(level == lv(j))
        sel = B.run_id == runs(i);
        plot(ax, B.h_mm(sel), B.SI(sel), '-', 'LineWidth', 1.3, 'DisplayName', runs(i));
    end
    yline(ax, 0, 'k:', 'HandleVisibility', 'off');  yline(ax, [0.8 -0.8], 'k--', 'HandleVisibility', 'off');
    xline(ax, 55, 'k:', 'HandleVisibility', 'off');
    ylim(ax, [-1 1]);  xlim(ax, [30 100]);  grid(ax, 'on');
    title(ax, sprintf('%s (%.2f L/s)', lv(j), 0.25 * j));
    if j == 1, ylabel(ax, '状態指数 SI（＋：反時計回り）'); end
    legend(ax, 'Location', 'best', 'FontSize', 8);
    ax = nexttile(tl, 3 + j);  hold(ax, 'on');
    for i = find(level == lv(j))
        sel = B.run_id == runs(i);
        plot(ax, B.h_mm(sel), B.G_over_q(sel), '-', 'LineWidth', 1.3);
    end
    yline(ax, 0, 'k:');  yline(ax, [1.33 -1.33], 'k--');  xline(ax, 55, 'k:');
    ylim(ax, [-5 5]);  xlim(ax, [30 100]);  grid(ax, 'on');
    xlabel(ax, '水深 h [mm]');
    if j == 1, ylabel(ax, '角運動量 G / q（＋：反時計回り）'); end
end
title(tl, '流入 12 ケースの単一渦の形成（10 s 平均，破線：形成の判定値，点線：h = a）');
exportgraphics(fig, fullfile(outDir, 'fig_gyre_formation.png'), 'Resolution', 200);

% ---- figure 2: jet centre offset and half width at x = 1.0 m
fig = figure('Color', 'w', 'Position', [50 50 1150 420], 'Visible', 'off');
tl = tiledlayout(fig, 1, 3, 'TileSpacing', 'compact', 'Padding', 'compact');
ax = nexttile(tl);  hold(ax, 'on');
for i = 1:12
    sel = B.run_id == runs(i);
    plot(ax, B.h_mm(sel), -B.dyjet_x10_m(sel) * 100, '-', 'Color', col.(level(i)), 'LineWidth', 1.0);
end
yline(ax, 0, 'k:');  xline(ax, 55, 'k:');  grid(ax, 'on');  xlim(ax, [30 100]);
xlabel(ax, '水深 h [mm]');  ylabel(ax, '噴流中心のずれ（x = 1.0 m）[cm]');
title(ax, '噴流の偏向（＋：画像の上側）');
ax = nexttile(tl);  hold(ax, 'on');
for i = 1:12
    sel = B.run_id == runs(i);
    plot(ax, B.h_mm(sel), B.bhalf_x10_m(sel) * 100, '-', 'Color', col.(level(i)), 'LineWidth', 1.0);
end
xline(ax, 55, 'k:');  grid(ax, 'on');  xlim(ax, [30 100]);  ylim(ax, [0 40]);
xlabel(ax, '水深 h [mm]');  ylabel(ax, '半値幅 b_{1/2}（x = 1.0 m）[cm]');  title(ax, '噴流の幅');
ax = nexttile(tl);  hold(ax, 'on');
hl = gobjects(1, 3);
for i = 1:12
    sel = B.run_id == runs(i);
    Up = Qnom(i) ./ (b * min(B.h_mm(sel) / 1000, a));
    hh = plot(ax, B.h_mm(sel), B.Uc_x10_m_s(sel) ./ Up, '-', 'Color', col.(level(i)), 'LineWidth', 1.0);
    hl(ceil(i / 4)) = hh;
end
xline(ax, 55, 'k:');  grid(ax, 'on');  xlim(ax, [30 100]);
xlabel(ax, '水深 h [mm]');  ylabel(ax, 'U_c(x = 1.0 m) / U_p(h)');  title(ax, '噴流中心の水面流速');
legend(ax, hl, {'low', 'medium', 'high'}, 'Location', 'best');
exportgraphics(fig, fullfile(outDir, 'fig_jet_deflection.png'), 'Resolution', 200);
close all

% =========================================================================
function [yj, bh, Uc] = iJet(x, y, u, x0, x1)
% Jet centre (max of the x-averaged u profile), half width at half maximum, centreline speed.
    cols = x(1, :) >= x0 & x(1, :) <= x1;
    prof = mean(u(:, cols), 2, 'omitnan');
    yy = y(:, 1);
    yj = NaN;  bh = NaN;  Uc = NaN;
    if nnz(isfinite(prof)) < 0.7 * numel(prof), return; end
    prof = fillmissing(prof, 'linear', 'EndValues', 'nearest');
    [Uc, im] = max(prof);
    if Uc <= 0, Uc = NaN; return; end
    yj = yy(im);
    half = 0.5 * Uc;
    i1 = im;  while i1 > 1 && prof(i1) > half, i1 = i1 - 1; end
    i2 = im;  while i2 < numel(prof) && prof(i2) > half, i2 = i2 + 1; end
    bh = 0.5 * abs(yy(i2) - yy(i1));
end

function [tF, hF] = iFirstStretch(flag, t, h, minDur)
% First time of a stretch where flag stays true for at least minDur seconds.
    tF = NaN;  hF = NaN;
    flag = flag(:) & isfinite(t(:));
    k = 1;  n = numel(flag);
    while k <= n
        if flag(k)
            e = k;  while e < n && flag(e + 1), e = e + 1; end
            dt = median(diff(t), 'omitnan');
            if (t(e) - t(k) + dt) >= minDur, tF = t(k);  hF = h(k);  return; end
            k = e + 1;
        else
            k = k + 1;
        end
    end
end
