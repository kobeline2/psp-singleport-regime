%% thread_compare.m  (shonai/thread)
% Thread axis (0706 inflow high video) vs experiment surface PIV (R0009-R0012
% band means) vs CFD S51 (z = 30 mm and top wet layer).
% Frame used for all directions ("thread frame"): angle 0 = +x (away from the
% port), positive = toward the side away from the jet-attached wall.
% Mapping assumption: thread row y_e = 0.5 is on the jet-attached wall side;
% the PIV runs and S51 attach to +y, so y_e maps to y = Ly - y_e and v flips sign.
%
% Run order (all files live in this folder):
%   1. thread_axes.m        thread axis angles from frames/t*.jpg  -> thread_axes.csv
%   2. thread_piv_points.m  PIV band means at the 15 points         -> piv_points.csv
%   3. cfd_thread_points.py on the WS, for another case (paste its numbers into cfdTab below):
%        Get-Content -Raw cfd_thread_points.py | ssh shonai@koshiba-ws "cd ~ && python3 - <case_dir> cc_<Sxx> 240 350 470 700"
%   4. this script                                                  -> thread_compare.txt, thread_piv_cfd_B3.png
S = fileparts(mfilename('fullpath'));
xs = 0.5:0.5:2.5; ye = [0.5 1.0 1.5];

% ---- threads: elongation-weighted axial mean over t = 30-360 s
T = readtable(fullfile(S,'thread_axes.csv'));
thAx = nan(3,5); thEl = nan(3,5);
for j = 1:3, for i = 1:5
    s = T(T.x == xs(i) & T.y == ye(j), :);
    w = min(s.elong, 40);
    z = sum(w .* exp(2i*deg2rad(s.axis))) / sum(w);
    thAx(j,i) = rad2deg(angle(z))/2; thEl(j,i) = median(s.elong);
end, end

% ---- PIV: mean over the four runs per band (PIV sampled at y 0.5/1.0/1.5)
P = readtable(fullfile(S,'piv_points.csv'), 'TextType','string');
bands = ["B1" "B2" "B3" "B4"];
pivU = nan(3,5,4); pivV = pivU;
for b = 1:4, for j = 1:3, for i = 1:5
    yP = 2.0 - ye(j);            % mirror (PIV sample rows are 0.5/1.0/1.5)
    m = P.band == bands(b) & P.x == xs(i) & abs(P.y - yP) < 1e-6;
    pivU(j,i,b) = mean(P.u(m), 'omitnan'); pivV(j,i,b) = -mean(P.v(m), 'omitnan');
end, end, end
pivDir = atan2d(pivV, pivU); pivSp = hypot(pivU, pivV) * 100;

cfdTab = cell(1,4);
% ---- CFD S51 (0.5 L/s), already in the thread frame. rows y_e 0.5/1.0/1.5, cols x 0.5..2.5
% columns: [speed_z30 dir_z30 speed_top dir_top], one block per depth (h 4/5/6/8 cm ~ B1/B2/B3/B4)
cfdTab{1} = [3.91 96 3.91 97; 9.95 -33 9.98 -33; 6.52 -7 6.51 -7; 4.42 19 4.43 19; 2.09 10 2.11 11;
        7.44 8 7.16 8; 3.95 -81 3.97 -83; 1.77 -104 1.78 -104; 2.54 155 2.55 156; 2.88 70 2.89 70;
        0.32 -20 0.34 -43; 3.63 -114 3.69 -115; 3.15 -155 3.17 -155; 2.80 165 2.86 166; 3.38 137 3.40 137];
cfdTab{2} = [2.29 82 2.35 81; 5.05 -53 5.14 -55; 3.79 -54 3.74 -54; 2.76 19 2.75 20; 3.54 45 3.57 46;
        1.72 -62 1.39 -93; 1.64 -72 1.64 -71; 2.41 -83 2.40 -84; 1.33 97 1.36 105; 3.36 109 3.37 110;
        0.75 -128 1.07 -127; 2.40 -139 2.56 -140; 3.29 -158 3.36 -158; 3.25 158 3.34 159; 2.59 134 2.63 135];
cfdTab{3} = [0.96 19 0.94 23; 4.95 -54 5.24 -57; 2.58 -51 2.44 -54; 2.18 13 2.18 18; 3.24 51 3.28 53;
        1.82 -32 1.11 -112; 2.09 -65 2.17 -67; 1.35 -68 1.30 -72; 0.10 165 0.14 162; 3.35 95 3.46 96;
        0.46 -166 0.79 -148; 3.43 -138 3.64 -137; 2.61 -158 2.73 -158; 2.44 170 2.53 171; 3.17 127 3.24 130];
cfdTab{4} = [0.68 -26 0.41 0; 5.55 -56 5.44 -58; 1.88 -41 1.62 -41; 1.46 3 1.45 5; 2.30 50 2.36 51;
        4.11 -8 1.58 -21; 1.88 -71 1.94 -77; 0.82 -76 0.78 -87; 0.35 58 0.25 138; 1.44 99 1.51 100;
        0.36 -98 0.63 -121; 2.38 -131 2.63 -136; 1.90 -154 1.98 -154; 1.45 160 1.60 168; 2.06 128 2.18 131];

axd = @(a,b) mod(a - b + 90, 180) - 90;     % axis difference (sign-free)
dd  = @(a,b) mod(a - b + 180, 360) - 180;   % direction difference
fid = fopen(fullfile(S,'thread_compare.txt'),'w');
for b = 1:4
    hcm = [4 5 6 8];
    fprintf(fid, '\n=== %s  (CFD h %d cm)\n', bands(b), hcm(b));
    fprintf(fid, ' x    y  | thread ax (elong) | PIV dir  sp[cm/s] | CFD30 dir sp | CFDtop dir sp | th-PIV th-CFD30 PIV-CFDtop\n');
    for j = 1:3, for i = 1:5
        k = (j-1)*5 + i; cc = cfdTab{b}(k,:);
        fprintf(fid, '%.1f  %.1f | %6.0f (%4.0f)     | %6.0f  %5.2f    | %6.0f %5.2f | %6.0f %5.2f  | %5.0f  %5.0f   %6.0f\n', ...
            xs(i), ye(j), thAx(j,i), thEl(j,i), pivDir(j,i,b), pivSp(j,i,b), cc(2), cc(1), cc(4), cc(3), ...
            axd(thAx(j,i), pivDir(j,i,b)), axd(thAx(j,i), cc(2)), dd(pivDir(j,i,b), cc(4)));
    end, end
end
fclose(fid);
type(fullfile(S,'thread_compare.txt'))
save(fullfile(S,'thread_compare.mat'), 'thAx','thEl','pivDir','pivSp','cfdTab','xs','ye');

% ---- figure: band B3, directions only (fixed arrow length) on a thread frame
im = imread(fullfile(S,'frames','t240.jpg'));
px = @(x) 300 + (x-0.5)*332; py = @(y) 175 + (y-0.5)*330;
b = 3; Lr = 55; cols = {[0.85 0.33 0.0], [0 0.45 0.95], [0 0.62 0.25]};
f = figure('Color','w','Position',[50 50 1400 820]); imshow(im); hold on
for j = 1:3, for i = 1:5
    x0 = px(xs(i)); y0 = py(ye(j)); cc = cfdTab{b}((j-1)*5+i,:);
    dirs = [pivDir(j,i,b), cc(4), cc(2)];
    for q = 1:3
        quiver(x0, y0, Lr*cosd(dirs(q)), Lr*sind(dirs(q)), 0, 'Color', cols{q}, 'LineWidth', 2.2, 'MaxHeadSize', 0.6);
    end
    text(x0-20, y0+38, sprintf('(%.1f,%.1f)', xs(i), ye(j)), 'FontSize', 8, 'Color', [0.2 0.2 0.2]);
end, end
h = gobjects(1,3);
for q = 1:3, h(q) = plot(nan, nan, '-', 'Color', cols{q}, 'LineWidth', 2.5); end
legend(h, {'実験 表面PIV (R0009-R0012 平均, B3 h 6-7.5 cm, 0.75 L/s)', 'CFD S51 水面 (h 6 cm, 0.5 L/s)', ...
    'CFD S51 z = 3 cm (h 6 cm)'}, 'Location', 'southoutside', 'FontSize', 11);
title('赤い糸 = 0706 inflow high (動画 t = 240 s). 矢印は向きのみ (長さ一定)', 'FontSize', 12);
exportgraphics(f, fullfile(S,'thread_piv_cfd_B3.png'), 'Resolution', 110);
close(f);
