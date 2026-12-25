% rv95_outflow_ratio_all.m -- 2026-12-25. Outflow R0013-R0024 (read-only on existing data).
% For each 5 mm depth bin: time-mean surface velocity toward the port, compared with the depth-mean
% velocity required by continuity (uniform drawdown):  u_cont(r) = Q * A_out(r) / (A * h * L_arc(r)).
%   ratio      = least-squares slope of measured inward velocity on u_cont over cells with 0.3 <= r <= 2.2 m
%   corr       = correlation between the two over the same cells (shape agreement)
%   sp_inst    = mean of frame-wise speed,  sp_mean = mean speed of the time-mean vector field
% Q is the nominal discharge. Output: out/outflow_ratio_bins.csv, out/fig_outflow_ratio.png

here = fileparts(mfilename('fullpath'));
outDir = fullfile(here, 'out');
runs = "R" + compose("%04d", 13:24);
Qnom = [repmat(0.25, 1, 4) repmat(0.50, 1, 4) repmat(0.75, 1, 4)] * 1e-3;
level = [repmat("low", 1, 4) repmat("medium", 1, 4) repmat("high", 1, 4)];
A = 5.7918;  yc = 0.981;  Lx = 2.952;  Ly = 1.962;  a = 0.055;
edges = 0.100:-0.005:0.030;                         % depth bin edges [m]

% continuity geometry: A_out(r) and arc length on a fine grid
[gx, gy] = meshgrid(linspace(0, Lx, 1200), linspace(0, Ly, 800));
gr = hypot(gx, gy - yc);  dA = (Lx / 1199) * (Ly / 799);
rTab = (0.05:0.01:3.2)';  geo = zeros(size(rTab));  % geo = A_out / L_arc [m]
for k = 1:numel(rTab)
    Aout = sum(gr(:) > rTab(k)) * dA;
    arc = sum(abs(gr(:) - rTab(k)) < 0.01) * dA / 0.02;
    geo(k) = Aout / max(arc, eps);
end

T = table();
for ir = 1:numel(runs)
    r = runs(ir);  Q = Qnom(ir);
    f = fullfile('H:\local', 'work', r, 'pivlab_single.mat');
    fm = readtable(fullfile('H:\local', 'derived', 'metrics', r, 'frame_metrics.csv'));
    x = h5read(f, '/piv/x');  y = h5read(f, '/piv/y');  rr = hypot(x, y - yc);
    ex = -x ./ rr;  ey = (yc - y) ./ rr;
    g = interp1(rTab, geo, rr, 'linear', NaN);
    sel = rr >= 0.3 & rr <= 2.2;
    h = fm.depth_m;  t = fm.time_s;
    for ib = 1:numel(edges) - 1
        idx = find(h <= edges(ib) & h > edges(ib + 1));
        if numel(idx) < 30, continue; end
        i0 = idx(1);  n = idx(end) - idx(1) + 1;
        u = h5read(f, '/piv/u', [1 1 i0], [size(x) n]);
        v = h5read(f, '/piv/v', [1 1 i0], [size(x) n]);
        U = mean(u, 3, 'omitnan');  V = mean(v, 3, 'omitnan');
        hm = mean(h(idx));
        ur = U .* ex + V .* ey;  uth = Q * g / (A * hm);
        ok = sel & isfinite(ur) & isfinite(uth);
        c = corrcoef(ur(ok), uth(ok));
        row = table(r, level(ir), Q * 1e3, mean(t(idx)), hm * 1e3, n, ...
            sum(ur(ok) .* uth(ok)) / sum(uth(ok) .^ 2), c(1, 2), ...
            mean(ur(ok)) * 1e3, mean(uth(ok)) * 1e3, ...
            mean(hypot(u, v), 'all', 'omitnan') * 1e3, mean(hypot(U, V), 'all', 'omitnan') * 1e3, ...
            'VariableNames', {'run_id', 'level', 'Q_Lps', 't_mid_s', 'depth_mm', 'n_frames', 'ratio', 'corr', ...
            'inward_mean_mm_s', 'continuity_mean_mm_s', 'speed_inst_mm_s', 'speed_meanvec_mm_s'});
        T = [T; row]; %#ok<AGROW>
    end
    fprintf('%s done\n', r);
end
writetable(T, fullfile(outDir, 'outflow_ratio_bins.csv'));

% figure: ratio against depth, one panel per flow level
fig = figure('Visible', 'off', 'Position', [100 100 1100 380], 'Color', 'w');
lv = ["low", "medium", "high"];  mk = {'o-', 's-', '^-', 'd-'};
for il = 1:3
    subplot(1, 3, il);  hold on;
    rs = unique(T.run_id(T.level == lv(il)), 'stable');
    for k = 1:numel(rs)
        m = T.run_id == rs(k);
        plot(T.depth_mm(m) / 10, T.ratio(m), mk{k}, 'LineWidth', 1.2, 'MarkerSize', 5, 'DisplayName', rs(k));
    end
    xline(a * 100, '--k', 'h = a', 'HandleVisibility', 'off', 'LabelVerticalAlignment', 'top');
    yline(0, ':k', 'HandleVisibility', 'off');
    set(gca, 'XDir', 'reverse', 'FontSize', 11);  xlim([3 10]);  ylim([-0.1 1.0]);  grid on;  box on;
    xlabel('depth [cm]');  title(lv(il));
    if il == 1, ylabel('measured / continuity'); end
    legend('Location', 'northwest', 'FontSize', 8);
end
exportgraphics(fig, fullfile(outDir, 'fig_outflow_ratio.png'), 'Resolution', 150);
close(fig);
disp(T(:, {'run_id', 'depth_mm', 'ratio', 'corr', 'speed_inst_mm_s', 'speed_meanvec_mm_s'}));
