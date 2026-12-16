% rv70_weak_zone_location.m -- where the weak-bed-flow area sits: gyre core and the four corners.
% Input : H:\local\derived\qc\review_20261215\<run>_blocks10.mat (rv10_extract_blocks.m)
% Output: out\weak_zone_location.csv
% u*_est = sqrt(0.009) * |V_surface| (same ASSUMPTION as rv50; not a measurement of the bed flow).
% Corner zone = the area that an R500 fillet would fill (outside the arc). Fields are mirrored so that
% the jet-attached side wall is at y = 0. "Core" = 0.3 m around the minimum of the smoothed speed in the
% interior; meaningful only for single-gyre runs.

here = fileparts(mfilename('fullpath'));
blkDir = 'H:\local\derived\qc\review_20261215';
L = 2.952;  W = 1.962;  R = 0.5;  rCore = 0.3;
level = repelem(["low" "medium" "high"], 4);
G = readtable(fullfile(here, 'out', 'gyre_runs.csv'), 'TextType', 'string');

T = table();
for i = 1:12
    run = "R" + compose("%04d", i);
    s = load(fullfile(blkDir, run + "_blocks10.mat"));
    [X, Y] = deal(double(s.x), double(s.y));
    if isvector(X), [X, Y] = meshgrid(X, Y); end
    sel = s.hB >= 0.075;
    u = mean(s.U(:, :, sel), 3, 'omitnan');  v = mean(s.V(:, :, sel), 3, 'omitnan');
    us = sqrt(0.009) * hypot(u, v) * 1000;                      % [mm/s]
    SI = G.SI_deep(G.run_id == run);
    if SI > 0, Y = W - Y; end                                    % jet-attached wall -> y = 0
    ok = isfinite(us);  weak = ok & us < 1;

    out = @(cx, cy, qx, qy) qx & qy & hypot(X - cx, Y - cy) > R;
    z.portJet = out(R, R, X < R, Y < R);          z.portOpp = out(R, W - R, X < R, Y > W - R);
    z.farJet = out(L - R, R, X > L - R, Y < R);   z.farOpp = out(L - R, W - R, X > L - R, Y > W - R);
    corner = z.portJet | z.portOpp | z.farJet | z.farOpp;
    z.portOppWide = X < 1.0 & Y > W / 2;                         % wide zone opposite to the jet, port side

    sm = us;  sm(~ok) = NaN;  sm = movmean(movmean(sm, 5, 1, 'omitnan'), 5, 2, 'omitnan');
    in = X > 0.6 & X < L - 0.4 & Y > 0.4 & Y < W - 0.4;
    tmp = sm;  tmp(~in) = Inf;  [~, j] = min(tmp(:));
    core = hypot(X - X(j), Y - Y(j)) < rCore;

    f = @(m) nnz(weak & m) / nnz(ok & m);                        % weak fraction inside a zone
    q = @(m) nnz(weak & m) / nnz(weak);                          % share of the total weak area
    T = [T; table(run, level(i), SI, nnz(weak) / nnz(ok), X(j), Y(j), f(core), q(core), ...
        f(z.portJet), f(z.portOpp), f(z.farJet), f(z.farOpp), f(corner), q(corner), ...
        f(z.portOppWide), q(z.portOppWide), median(us(ok & corner)), median(us(ok & core)), ...
        nnz(ok & corner) / nnz(corner), nnz(weak & ~corner) / nnz(ok & ~corner), ...
        'VariableNames', {'run_id', 'level', 'SI_deep', 'weak_all', 'core_x', 'core_y', 'weak_in_core', 'share_core', ...
        'weak_portJet', 'weak_portOpp', 'weak_farJet', 'weak_farOpp', 'weak_corners', 'share_corners', ...
        'weak_portOppWide', 'share_portOppWide', 'ustar_med_corners', 'ustar_med_core', ...
        'valid_corners', 'weak_without_corners'})]; %#ok<AGROW>
end
writetable(T, fullfile(here, 'out', 'weak_zone_location.csv'));
disp(T(:, 1:10));  disp(T(:, [1 11:20]));
