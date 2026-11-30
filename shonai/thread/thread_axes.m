%% thread_axes.m  (shonai/thread)
% Axis angle of each of the 15 threads from top-view frames (frames/tNNN.jpg,
% 1280x720, taken from "0706 inflow_high.MP4" with ffmpeg -ss NNN ... -vf scale=1280:-1).
% Red pixels in a box around each needle -> largest blob -> principal axis.
% Angle: 0 = +x (away from the port), positive = image down. Axis only (no sign).
% elong = eigenvalue ratio; small (< ~10) means the thread is curled.
% Needle pixel positions are read off the 1280x720 frame (x 0.5..2.5 m, y 0.5..1.5 m).
here = fileparts(mfilename('fullpath'));
cx = [300 470 645 810 965]; cy = [175 335 505]; W = 130; H = 110;
ts = [30 60 120 180 240 300 360];
T = table();
for t = ts
    a = double(imread(fullfile(here, 'frames', sprintf('t%03d.jpg', t))));
    for j = 1:3
        for i = 1:5
            c = a(cy(j)-H/2+1:cy(j)+H/2, cx(i)-W/2+1:cx(i)+W/2, :);
            red = c(:,:,1) - (c(:,:,2) + c(:,:,3))/2; red = red - median(red(:));
            thr = max(5, 0.45*prctile(red(:), 99.8));
            L = bwlabel(bwareaopen(red > thr, 10), 8);
            if max(L(:)) == 0, continue; end
            st = regionprops(L, 'Area'); [~, k] = max([st.Area]); [yy, xx] = find(L == k);
            if numel(xx) < 15, continue; end
            [V, D] = eig(cov([xx-mean(xx) yy-mean(yy)]));
            [ev, kk] = sort(diag(D), 'descend'); v = V(:, kk(1));
            ang = mod(atan2d(v(2), v(1)) + 90, 180) - 90;
            T = [T; table(0.5*i, 0.5*j, t, ang, ev(1)/max(ev(2), 1e-9), numel(xx), ...
                'VariableNames', {'x','y','t','axis','elong','npix'})]; %#ok<AGROW>
        end
    end
end
writetable(T, fullfile(here, 'thread_axes.csv'));
fprintf('wrote %d rows\n', height(T));
