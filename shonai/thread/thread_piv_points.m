%% thread_piv_points.m  (shonai/thread)
% Band-mean surface velocity of the inflow-high runs R0009-R0012 at the 15
% thread-needle points (x 0.5:0.5:2.5 m, y 0.5/1.0/1.5 m), averaged within a
% 3 cm radius. Output: piv_points.csv in this folder.
here = fileparts(mfilename('fullpath'));
repoRoot = fileparts(fileparts(here));
addpath(repoRoot); init
outCsv = fullfile(here, 'piv_points.csv');

runs = ["R0009" "R0010" "R0011" "R0012"];
xs = 0.5:0.5:2.5; ys = [0.5 1.0 1.5]; R = 0.03;
bands = readtable(cfg.DEPTH_BANDS_CSV, 'TextType', 'string');
out = table();
for r = runs
    fprintf('%s loading...\n', r);
    S = load(fullfile(cfg.WORK_DIR, char(r), cfg.PIV_SINGLE_MAT), 'piv');
    M = load(fullfile(cfg.DERIVED_METRICS_DIR, char(r), 'frame_metrics.mat'), 'frameMetrics');
    F = compute_band_mean_field(S.piv, M.frameMetrics.band_id, bands);
    if r == runs(1)
        fprintf('grid x %.3f..%.3f, y %.3f..%.3f\n', min(F(1).x(:)), max(F(1).x(:)), min(F(1).y(:)), max(F(1).y(:)));
    end
    for b = 1:numel(F)
        for yy = ys
            for xx = xs
                m = hypot(F(b).x - xx, F(b).y - yy) < R & ~isnan(F(b).Ubar);
                u = mean(F(b).Ubar(m)); v = mean(F(b).Vbar(m));
                out = [out; table(r, F(b).band_id, xx, yy, u, v, nnz(m), ...
                    'VariableNames', {'run','band','x','y','u','v','n'})]; %#ok<AGROW>
            end
        end
    end
    clear S
end
writetable(out, outCsv);
fprintf('wrote %d rows\n', height(out));
