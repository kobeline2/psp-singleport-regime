% rv10_extract_blocks.m -- 10 s block means of surface PIV, whole run, inflow R0001-R0012.
% Review tool (2026-12-15), not part of the s10-s40 pipeline. Read-only on existing data.
% Same reading and masking as tmp/cfd_review/jetcmp/extract_piv_blocks.m (typevector == 0 -> NaN),
% but for all 12 inflow runs and the whole record (depth 30 -> 100 mm).
% Output (new folder): H:\local\derived\qc\review_20261215\<run>_blocks10.mat

runs = "R" + compose("%04d", 1:12);
dataRoot = 'H:\local';
outDir = fullfile(dataRoot, 'derived', 'qc', 'review_20261215');
if ~isfolder(outDir), mkdir(outDir); end

BLOCK_S = 10;       % block length [s]
FIT_HALF_S = 30;    % half window of the local linear fit to the 1 mm logger depth [s]
CHUNK = 1500;       % frames per read

for r = runs
    outFile = fullfile(outDir, r + "_blocks10.mat");
    if isfile(outFile), fprintf('%s: exists, skipped\n', r); continue; end
    f = fullfile(dataRoot, 'work', r, 'pivlab_single.mat');
    fm = readtable(fullfile(dataRoot, 'derived', 'metrics', r, 'frame_metrics.csv'));
    tFrame = fm.time_s;  nF = numel(tFrame);
    x = h5read(f, '/piv/x');  y = h5read(f, '/piv/y');

    edges = 0:BLOCK_S:(floor(tFrame(end) / BLOCK_S) * BLOCK_S);
    nB = numel(edges) - 1;
    blk = discretize(tFrame, edges);            % NaN for the incomplete last block
    sumU = zeros([size(x) nB]);  sumV = sumU;  cnt = sumU;
    for i0 = 1:CHUNK:nF
        n = min(CHUNK, nF - i0 + 1);
        u = h5read(f, '/piv/u', [1 1 i0], [size(x) n]);
        v = h5read(f, '/piv/v', [1 1 i0], [size(x) n]);
        tv = h5read(f, '/piv/typevector', [1 1 i0], [size(x) n]);
        ok = (tv ~= 0) & isfinite(u) & isfinite(v);
        u(~ok) = 0;  v(~ok) = 0;
        for k = 1:n
            b = blk(i0 + k - 1);
            if isnan(b), continue; end
            sumU(:, :, b) = sumU(:, :, b) + u(:, :, k);
            sumV(:, :, b) = sumV(:, :, b) + v(:, :, k);
            cnt(:, :, b) = cnt(:, :, b) + ok(:, :, k);
        end
    end
    U = sumU ./ cnt;  V = sumV ./ cnt;          % NaN where no valid vector in the block
    tB = NaN(nB, 1);  hB = NaN(nB, 1);  nFr = zeros(nB, 1);
    for b = 1:nB
        sel = find(blk == b);
        if isempty(sel), continue; end
        tB(b) = mean(tFrame(sel));  nFr(b) = numel(sel);
        w = abs(tFrame - tB(b)) <= FIT_HALF_S;
        p = polyfit(tFrame(w), fm.depth_m(w), 1);
        hB(b) = polyval(p, tB(b));
    end
    validFrac = squeeze(mean(cnt > 0, [1 2]));
    save(outFile, 'x', 'y', 'U', 'V', 'tB', 'hB', 'nFr', 'validFrac', '-v7');
    fprintf('%s: %d frames, %d blocks, h %.1f -> %.1f mm, y(1,1)=%.3f y(end,1)=%.3f\n', ...
        r, nF, nB, hB(1) * 1000, hB(end) * 1000, y(1, 1), y(end, 1));
end
