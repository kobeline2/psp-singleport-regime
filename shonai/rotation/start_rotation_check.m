% start_rotation_check.m -- coarse PIV (2 s frame pairs, 64 px tiles) on 1920-px gray frames to get the
% basin-scale rotation at the start (0-20 s, depth 30 mm), at 120-140 s and at the end of each video.
% Rotation index I = mean(x v - y u) / mean(r |V|) about the basin centre, y up: +1 = solid CCW in the image.
% The sign at the end of each run matches the recorded direction (CCW > 0) for all 9 runs.
% Frames come from start_rotation_frames.py. This is a quick check, not the project PIV pipeline.
repoRoot = fileparts(fileparts(fileparts(mfilename('fullpath'))));
base = fullfile(repoRoot, 'local', 'work', 'rotation_frames');
runs = [3 4 5 6 7 8 12 25 27];
roi = [230 1705 60 1030];          % x1 x2 y1 y2 (px) of the water surface in the 1920-px frame
mmpx = 2952 / (roi(2) - roi(1));   % approx mm per px
tile = 64; dt = 2;
fprintf('run   group      I_rot   mean|V| mm/s  n_vec   (I>0 = CCW in the image)\n');
for r = runs
    d = fullfile(base, sprintf('R%04d', r));
    names = {'start 0-20s', '120-140s', 'end'};
    for g = 1:3
        Is = []; Vs = []; ns = [];
        for k = (g-1)*11 + (0:9)
            A = double(imread(fullfile(d, sprintf('f%02d.png', k))));
            B = double(imread(fullfile(d, sprintf('f%02d.png', k+1))));
            [x, y, u, v] = coarse_piv(A, B, roi, tile);
            u = u * mmpx / dt; v = -v * mmpx / dt;   % mm/s, y up
            xc = x - mean(roi(1:2)); yc = -(y - mean(roi(3:4)));
            sp = hypot(u, v); ok = isfinite(sp);
            Is(end+1) = mean(xc(ok).*v(ok) - yc(ok).*u(ok)) / mean(hypot(xc(ok), yc(ok)) .* sp(ok)); %#ok<AGROW>
            Vs(end+1) = mean(sp(ok)); ns(end+1) = nnz(ok); %#ok<AGROW>
        end
        fprintf('R%04d %-12s %+6.2f (%+5.2f..%+5.2f)  %5.1f   %4.0f\n', r, names{g}, median(Is), min(Is), max(Is), median(Vs), median(ns));
    end
end

function [X, Y, U, V] = coarse_piv(A, B, roi, tile)
xs = roi(1):tile:roi(2)-tile; ys = roi(3):tile:roi(4)-tile;
[X, Y, U, V] = deal(nan(numel(ys), numel(xs)));
for i = 1:numel(ys)
    for j = 1:numel(xs)
        a = A(ys(i):ys(i)+tile-1, xs(j):xs(j)+tile-1); b = B(ys(i):ys(i)+tile-1, xs(j):xs(j)+tile-1);
        X(i,j) = xs(j) + tile/2; Y(i,j) = ys(i) + tile/2;
        if std(a(:)) < 8 || std(b(:)) < 8, continue; end
        a = (a - mean(a(:))) / std(a(:)); b = (b - mean(b(:))) / std(b(:));
        c = fftshift(real(ifft2(conj(fft2(a)) .* fft2(b)))) / numel(a);
        [pk, idx] = max(c(:)); [pi_, pj] = ind2sub(size(c), idx);
        c2 = c; c2(max(pi_-3,1):min(pi_+3,tile), max(pj-3,1):min(pj+3,tile)) = -Inf;
        if pk < 0.15 || pk < 1.3 * max(c2(:)) || pi_ < 2 || pj < 2 || pi_ > tile-1 || pj > tile-1, continue; end
        sub = @(m, z, p) 0.5 * (log(max(m,1e-6)) - log(max(p,1e-6))) / (log(max(m,1e-6)) - 2*log(max(z,1e-6)) + log(max(p,1e-6)));
        dy = pi_ - (tile/2 + 1) + sub(c(pi_-1,pj), c(pi_,pj), c(pi_+1,pj));
        dx = pj - (tile/2 + 1) + sub(c(pi_,pj-1), c(pi_,pj), c(pi_,pj+1));
        U(i,j) = dx; V(i,j) = dy;
    end
end
% drop outliers against the 3x3 median
[Um, Vm] = deal(nan(size(U)));
for i = 1:size(U,1)
    for j = 1:size(U,2)
        ii = max(i-1,1):min(i+1,size(U,1)); jj = max(j-1,1):min(j+1,size(U,2));
        Um(i,j) = median(U(ii,jj), 'all', 'omitnan'); Vm(i,j) = median(V(ii,jj), 'all', 'omitnan');
    end
end
bad = hypot(U - Um, V - Vm) > 3 + 0.5 * hypot(Um, Vm);
U(bad) = NaN; V(bad) = NaN;
X = X(:); Y = Y(:); U = U(:); V = V(:);
end
