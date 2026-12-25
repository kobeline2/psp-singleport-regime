% rv93_outflow_radial.m -- 2026-12-25 quick check (read-only on existing data; prints only, saves nothing).
% Outflow: time-mean surface velocity toward the port, binned by distance r from the port,
% compared with the depth-mean velocity required by continuity (uniform drawdown of the water level):
%   u_cont(r) = Q * A_out(r) / (A * h * L_arc(r))
% A_out(r) = plan area farther than r from the port, L_arc(r) = arc length inside the basin.
% Result is quoted in review_20261225_completeness.md (section D1).

runs = ["R0021","R0024","R0017","R0013"];  Qs = [0.75 0.75 0.5 0.25] * 1e-3;   % nominal discharge [m3/s]
A = 5.7918;  yc = 0.981;  Lx = 2.952;  Ly = 1.962;                             % measured inner dimensions
rE = [0.3 0.6 1.0 1.5 2.2 3.0];                                                % r bins [m]
[gx, gy] = meshgrid(linspace(0, Lx, 600), linspace(0, Ly, 400));
gr = hypot(gx, gy - yc);  dA = (Lx / 599) * (Ly / 399);

for ir = 1:numel(runs)
    r = runs(ir);  Q = Qs(ir);
    f = fullfile('H:\local', 'work', r, 'pivlab_single.mat');
    fm = readtable(fullfile('H:\local', 'derived', 'metrics', r, 'frame_metrics.csv'));
    x = h5read(f, '/piv/x');  y = h5read(f, '/piv/y');  rr = hypot(x, y - yc);
    ex = -x ./ rr;  ey = (yc - y) ./ rr;                 % unit vector pointing to the port (x = 0, y = yc)
    t = fm.time_s;  h = fm.depth_m;
    wins = {t < 60, t >= 60 & t < 180, t >= 180 & t < 300, h <= 0.050 & h > 0.040, h <= 0.040};
    names = ["0-60s", "60-180s", "180-300s", "h40-50", "h<40"];
    fprintf('%s Q=%.2f L/s\n', r, Q * 1e3);
    for iw = 1:numel(wins)
        idx = find(wins{iw});  if numel(idx) < 20, continue; end
        i0 = idx(1);  n = idx(end) - idx(1) + 1;
        u = h5read(f, '/piv/u', [1 1 i0], [size(x) n]);
        v = h5read(f, '/piv/v', [1 1 i0], [size(x) n]);
        tv = h5read(f, '/piv/typevector', [1 1 i0], [size(x) n]);
        U = mean(u, 3, 'omitnan');  V = mean(v, 3, 'omitnan');
        spInst = mean(hypot(u, v), 'all', 'omitnan');     % mean of the frame-wise speed
        spMean = mean(hypot(U, V), 'all', 'omitnan');     % speed of the time-mean vector
        hm = mean(h(idx));  ur = U .* ex + V .* ey;       % time-mean velocity toward the port
        s = sprintf('  %-8s n=%4d h=%5.1fmm TV1=%.2f <|u|>inst=%.2f |<u>|=%.2f mm/s | inward/continuity by r:', ...
            names(iw), n, hm * 1e3, mean(tv(:) == 1), spInst * 1e3, spMean * 1e3);
        for k = 1:numel(rE) - 1
            m = rr >= rE(k) & rr < rE(k + 1);  rm = (rE(k) + rE(k + 1)) / 2;
            Aout = sum(gr(:) > rm) * dA;  arc = sum(abs(gr(:) - rm) < 0.01) * dA / 0.02;
            uth = Q * Aout / (A * hm * arc);
            s = [s sprintf(' [%.1f-%.1f] %.2f/%.2f', rE(k), rE(k + 1), mean(ur(m), 'omitnan') * 1e3, uth * 1e3)]; %#ok<AGROW>
        end
        disp(s)
    end
end
