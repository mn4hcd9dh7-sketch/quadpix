%% VLSI project 11093 - image compression study (RLE vs Huffman vs JPEG)
% Runs the three "standard" compressors on every image in ../images/<category>/
% and reports compression ratio and the reconstruction error of each image:
%   MSE = mean((decoded-original).^2), MAE = mean(|decoded-original|), MaxErr = max |error|,
%   PSNR = 10*log10(255^2/MSE), SSIM (Wang et al. 2004). Lossless methods have zero error.
%   Entropy H = -sum(p.*log2(p)) of the gray-level histogram (bits/pixel): the lower bound for
%   any coder that codes each pixel independently (e.g. Huffman needs H <= bpp < H+1).
%
%   RLE     : byte-wise (value,count) pairs, count 1..255, raster-scan order. Lossless.
%   Huffman : static Huffman code over the 256 gray levels. Lossless.
%             Size = coded bits + 256-byte table of code lengths (canonical Huffman).
%   JPEG    : baseline JPEG written by MATLAB's imwrite, Quality = 75 (the default). Lossy.
%
% Uses the Image Processing Toolbox psnr/ssim when installed; otherwise the equivalent
% functions below (same PSNR, SSIM within ~1e-3). Run from any folder; R2018b or newer.
% Output: ../results/results_per_image.csv, ../results/summary_per_category.csv, figures (.png)

clear; clc; close all;

jpegQuality = 75;                       % "standard" JPEG quality
reps        = 3;                        % timing repetitions per encode/decode (fastest is kept)
hasIPT = license('test', 'image_toolbox') && exist('ssim', 'file') > 0;
if hasIPT, qpsnr = @psnr; qssim = @ssim; else, qpsnr = @calc_psnr; qssim = @calc_ssim; end
fprintf('PSNR/SSIM from: %s\n', string(ifelse(hasIPT)));
categories  = {'textured', 'blobs', 'high_frequency', 'medical', 'qr_barcodes', 'natural', 'gradients_noise'};

here    = fileparts(mfilename('fullpath'));
addpath(fullfile(here, 'codecs'));
imgRoot = fullfile(here, '..', 'images');
outDir  = fullfile(here, '..', 'results');
if ~exist(outDir, 'dir'), mkdir(outDir); end

rows = {};   % Category, Image, Method, OrigBytes, CompBytes, CR, BPP, PSNR, SSIM, MSE, MAE, MaxErr, SavedPct, Encode_ms, Decode_ms, Entropy_bpp
for c = 1:numel(categories)
    cat = categories{c};
    files = dir(fullfile(imgRoot, cat, '*.png'));
    fprintf('\n=== %s (%d images) ===\n', cat, numel(files));
    for k = 1:numel(files)
        name = files(k).name;
        img  = imread(fullfile(files(k).folder, name));
        if size(img, 3) == 3, img = 0.299*double(img(:,:,1)) + 0.587*double(img(:,:,2)) + 0.114*double(img(:,:,3)); end
        img  = uint8(img);
        orig = numel(img);                                  % bytes at 8 bit/pixel
        pr   = accumarray(double(img(:)) + 1, 1, [256 1]) / orig;   % gray-level probabilities
        H    = -sum(pr(pr > 0) .* log2(pr(pr > 0)));       % Shannon entropy, bits/pixel

        % Each encode/decode is run `reps` times and the fastest run is kept (standard benchmarking).
        % ---- RLE (lossless) ----
        [rleEnc, r]   = bench(@() rle_encode(img), reps);
        [rleDec, out] = bench(@() rle_decode(r, size(img)), reps);
        assert(isequal(out, img), 'RLE round trip failed: %s', name);
        rleBytes = 2 * numel(r.vals);                       % 1 byte value + 1 byte count per pair

        % ---- Huffman (lossless; real bitstream, table of 256 code lengths in front) ----
        [hufEnc, h]   = bench(@() huff_encode(img), reps);
        [hufDec, out] = bench(@() huff_decode(h), reps);
        assert(isequal(out, img), 'Huffman round trip failed: %s', name);
        hufBytes = numel(h.bytes) + 256;

        % ---- JPEG (lossy; MATLAB's compiled libjpeg, timing includes writing/reading the file) ----
        tmp = [tempname '.jpg'];
        jpgEnc   = bench(@() imwrite(img, tmp, 'jpg', 'Quality', jpegQuality), reps, false);
        jpgBytes = dir(tmp).bytes;
        [jpgDec, rec] = bench(@() imread(tmp), reps);
        delete(tmp);

        saved = @(b) 100 * (1 - b / orig);                  % % of space saved (negative = file grew)
        rows(end+1, :) = {cat, name, 'RLE',     orig, rleBytes, orig/rleBytes, 8*rleBytes/orig, Inf, 1, 0, 0, 0, saved(rleBytes), rleEnc, rleDec, H};
        rows(end+1, :) = {cat, name, 'Huffman', orig, hufBytes, orig/hufBytes, 8*hufBytes/orig, Inf, 1, 0, 0, 0, saved(hufBytes), hufEnc, hufDec, H};
        err = double(rec) - double(img);                    % pixel error (decoded - original)
        mse = mean(err(:).^2);  mae = mean(abs(err(:)));  maxErr = max(abs(err(:)));
        rows(end+1, :) = {cat, name, 'JPEG',    orig, jpgBytes, orig/jpgBytes, 8*jpgBytes/orig, qpsnr(rec, img), qssim(rec, img), mse, mae, maxErr, saved(jpgBytes), jpgEnc, jpgDec, H};
        fprintf('%-28s H %4.2f b/px | CR: RLE %6.2f Huff %5.2f JPEG %6.2f | ms enc/dec: RLE %4.0f/%4.0f Huff %5.0f/%5.0f JPEG %3.0f/%3.0f | JPEG MSE %6.2f MAE %5.2f PSNR %5.1f\n', ...
            name, H, orig/rleBytes, orig/hufBytes, orig/jpgBytes, rleEnc, rleDec, hufEnc, hufDec, jpgEnc, jpgDec, mse, mae, rows{end,8});
    end
end

T = cell2table(rows, 'VariableNames', ...
    {'Category','Image','Method','OrigBytes','CompBytes','CR','BPP','PSNR_dB','SSIM','MSE','MAE','MaxErr','SavedPct','Encode_ms','Decode_ms','Entropy_bpp'});
T.Category = categorical(T.Category, categories);
T.Method   = categorical(T.Method, {'RLE','Huffman','JPEG'});
writetable(T, fullfile(outDir, 'results_per_image.csv'));

%% Summary per category and method (mean over the images)
S = groupsummary(T, {'Category','Method'}, 'mean', {'CR','SavedPct','BPP','Entropy_bpp','Encode_ms','Decode_ms','SSIM','MSE','MAE'});
Tj = T(T.Method == 'JPEG', :);
Tj.PSNR_finite = Tj.PSNR_dB; Tj.PSNR_finite(isinf(Tj.PSNR_finite)) = NaN;   % Inf = exact reconstruction
P = groupsummary(Tj, 'Category', 'mean', 'PSNR_finite');                   % mean over the non-exact images
P.ExactImages = groupsummary(Tj, 'Category', @(x) sum(isinf(x)), 'PSNR_dB').fun1_PSNR_dB;
P.Properties.VariableNames{'mean_PSNR_finite'} = 'mean_PSNR_dB';
S.GroupCount = [];
disp(S); disp(P);
writetable(S, fullfile(outDir, 'summary_per_category.csv'));

%% Figures
CR = zeros(numel(categories), 3);
for c = 1:numel(categories)
    for m = 1:3
        meths = {'RLE','Huffman','JPEG'};
        CR(c, m) = mean(T.CR(T.Category == categories{c} & T.Method == meths{m}));
    end
end
f1 = figure('Name', 'Mean compression ratio', 'Position', [100 100 1200 520]);
bar(categorical(strrep(categories, '_', ' '), strrep(categories, '_', ' ')), CR);
yline(1, 'k--'); set(gca, 'YScale', 'log'); ylim([0.3 200]); grid on;
ylabel('compression ratio (log scale; <1 = file grew)');
legend({'RLE','Huffman','JPEG'}, 'Location', 'northwest');
title(sprintf('Mean compression ratio per image category (JPEG Q=%d)', jpegQuality));
saveas(f1, fullfile(outDir, 'compression_ratio_per_category.png'));

f2 = figure('Name', 'Per-image compression ratio'); hold on;
for m = {'RLE','Huffman','JPEG'}
    sel = T.Method == m{1};
    plot(find(sel), T.CR(sel), 'o-', 'DisplayName', m{1}); %#ok<*FNDSB>
end
hold off; set(gca, 'YScale', 'log'); grid on; xlabel('row index in results table'); ylabel('compression ratio');
legend show; title('Compression ratio for every image');
saveas(f2, fullfile(outDir, 'compression_ratio_per_image.png'));

f3 = figure('Name', 'JPEG quality');
catLabels = categorical(strrep(categories, '_', ' '), strrep(categories, '_', ' '));
subplot(1, 2, 1); bar(catLabels, P.mean_PSNR_dB); ylabel('mean PSNR (dB)'); grid on;
title(sprintf('JPEG Q=%d: PSNR', jpegQuality));
subplot(1, 2, 2); bar(catLabels, arrayfun(@(i) mean(Tj.SSIM(Tj.Category == categories{i})), 1:numel(categories))); ylabel('mean SSIM'); grid on;
title(sprintf('JPEG Q=%d: SSIM', jpegQuality));
saveas(f3, fullfile(outDir, 'jpeg_quality_per_category.png'));
fprintf('\nDone. Results saved in %s\n', outDir);

%% ===================== local functions (codecs live in ./codecs) =====================
function [ms, out] = bench(f, reps, hasOut)
% Fastest of `reps` runs, in milliseconds.
    if nargin < 3, hasOut = true; end
    ms = inf; out = [];
    for r = 1:reps
        t0 = tic;
        if hasOut, out = f(); else, f(); end
        ms = min(ms, toc(t0) * 1000);
    end
end

function p = calc_psnr(a, b)
    mse = mean((double(a(:)) - double(b(:))).^2);
    p = 10 * log10(255^2 / mse);
end

function s = calc_ssim(a, b)
% Standard SSIM (Wang et al. 2004): 11x11 Gaussian window, sigma 1.5, K1=0.01, K2=0.03, L=255.
    a = double(a); b = double(b);
    g = exp(-((-5:5).^2) / (2 * 1.5^2)); g = g / sum(g);
    f = @(x) conv2(g, g, x, 'valid');
    C1 = (0.01 * 255)^2; C2 = (0.03 * 255)^2;
    ma = f(a); mb = f(b);
    va = f(a.^2) - ma.^2; vb = f(b.^2) - mb.^2; cab = f(a.*b) - ma.*mb;
    m = ((2*ma.*mb + C1) .* (2*cab + C2)) ./ ((ma.^2 + mb.^2 + C1) .* (va + vb + C2));
    s = mean(m(:));
end

function t = ifelse(hasIPT)
    if hasIPT, t = 'Image Processing Toolbox'; else, t = 'built-in fallback (no toolbox)'; end
end
