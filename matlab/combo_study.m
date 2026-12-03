%% Combinations of RLE, Huffman, prediction (DPCM / MED) and quantization, on all 210 images
% Sizes are exact: every Huffman stage is sized from its real code lengths (sum freq .* length)
% plus a 256-byte table of code lengths per Huffman stage. Every lossless chain is decoded and
% compared with the original (prediction chains on the first image of each category, MED decoding
% is a slow pixel loop in MATLAB).
%
%   RLE                 : (value, count) byte pairs                                   [lossless]
%   Huffman             : Huffman over gray levels                                     [lossless]
%   RLE+Huff            : RLE, then Huffman on the values and on the counts            [lossless]
%   DPCM+Huff           : left-neighbour difference (mod 256), then Huffman            [lossless]
%   DPCM+RLE+Huff       : differences -> RLE -> Huffman on values and counts           [lossless]
%   MED+Huff            : JPEG-LS median edge predictor (uses left, up, up-left)       [lossless]
%   NL4+DPCM+RLE+Huff   : quantize with step 4 (max error 2), then DPCM+RLE+Huff       [near-lossless]
% Output: ../results/combos_per_image.csv, ../results/combos_summary.csv

clear; clc;
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, 'codecs'));
imgRoot = fullfile(here, '..', 'images'); outDir = fullfile(here, '..', 'results');
categories = {'textured', 'blobs', 'high_frequency', 'medical', 'qr_barcodes', 'natural', 'gradients_noise'};
methods = {'RLE', 'Huffman', 'RLE+Huff', 'DPCM+Huff', 'DPCM+RLE+Huff', 'MED+Huff', 'NL4+DPCM+RLE+Huff'};

rows = {};
for c = 1:numel(categories)
    files = dir(fullfile(imgRoot, categories{c}, '*.png'));
    for k = 1:numel(files)
        img = imread(fullfile(files(k).folder, files(k).name));
        N = numel(img);
        x = double(img);

        % --- building blocks ---
        d    = dpcm(x);                                % residuals 0..255
        med  = med_residual(x);
        q    = round(x / 4);                           % near-lossless: 0..64, reconstruct q*4 (clipped)
        dq   = dpcm(q);

        r  = rle_encode(img);
        rd = rle_encode(uint8(d));
        rq = rle_encode(uint8(dq));

        bytes = [ 2 * numel(r.vals), ...
                  hbytes(x(:)), ...
                  hbytes(double(r.vals)) + hbytes(double(r.cnts)), ...
                  hbytes(d(:)), ...
                  hbytes(double(rd.vals)) + hbytes(double(rd.cnts)), ...
                  hbytes(med(:)), ...
                  hbytes(double(rq.vals)) + hbytes(double(rq.cnts)) ];

        % --- checks: the chains must decode back ---
        assert(isequal(rle_decode(r, size(img)), img));
        assert(isequal(undpcm(double(rle_decode(rd, size(img)))), x), 'DPCM+RLE did not round-trip');
        recq = min(undpcm(double(rle_decode(rq, size(img)))) * 4, 255);
        maxErrNL = max(abs(recq(:) - x(:)));
        assert(maxErrNL <= 2, 'near-lossless error above 2');
        if k == 1, assert(isequal(unmed(med), x), 'MED did not round-trip'); end
        mseNL = mean((recq(:) - x(:)).^2);

        for m = 1:numel(methods)
            lossy = m == numel(methods);
            rows(end+1, :) = {categories{c}, files(k).name, methods{m}, N, bytes(m), N / bytes(m), ...
                              lossy * maxErrNL, lossy * mseNL}; %#ok<AGROW>
        end
    end
    fprintf('%s done\n', categories{c});
end

T = cell2table(rows, 'VariableNames', {'Category','Image','Method','OrigBytes','CompBytes','CR','MaxErr','MSE'});
T.Category = categorical(T.Category, categories); T.Method = categorical(T.Method, methods);
writetable(T, fullfile(outDir, 'combos_per_image.csv'));

% summary: mean ratio, and total ratio (all originals / all compressed, robust to a few extreme images)
S = groupsummary(T, {'Category','Method'}, {'mean','median'}, 'CR');
G = groupsummary(T, {'Category','Method'}, 'sum', {'OrigBytes','CompBytes'});
S.total_CR = G.sum_OrigBytes ./ G.sum_CompBytes;
writetable(S, fullfile(outDir, 'combos_summary.csv'));

% print as a category x method table of total ratios
fprintf('\nTotal compression ratio (sum of originals / sum of compressed) per category:\n%-16s', '');
fprintf('%19s', methods{:}); fprintf('\n');
for c = 1:numel(categories)
    fprintf('%-16s', categories{c});
    for m = 1:numel(methods)
        fprintf('%19.2f', S.total_CR(S.Category == categories{c} & S.Method == methods{m}));
    end
    fprintf('\n');
end
fprintf('%-16s', 'ALL 210');
for m = 1:numel(methods)
    sel = T.Method == methods{m};
    fprintf('%19.2f', sum(T.OrigBytes(sel)) / sum(T.CompBytes(sel)));
end
fprintf('\n');

%% ---------------- helpers ----------------
function b = hbytes(sym)
% exact Huffman-coded size in bytes of a symbol stream (values 0..255) + 256-byte table of code lengths
    f = accumarray(sym(:) + 1, 1, [256 1]);
    b = ceil(sum(f .* huff_code_lengths(f)) / 8) + 256;
end

function d = dpcm(x)
% residual = pixel - left neighbour (mod 256); the first pixel of every row is kept as is
    d = mod([x(:, 1), diff(x, 1, 2)], 256);
end

function x = undpcm(d)
    x = mod(cumsum(d, 2), 256);
end

function e = med_residual(x)
% JPEG-LS / LOCO-I median edge detector: a = left, b = up, c = up-left (0 outside the image)
    a = [zeros(size(x, 1), 1), x(:, 1:end-1)];
    b = [zeros(1, size(x, 2)); x(1:end-1, :)];
    c = [zeros(1, size(x, 2)); a(1:end-1, :)];
    p = a + b - c;
    p(c >= max(a, b)) = min(a(c >= max(a, b)), b(c >= max(a, b)));
    p(c <= min(a, b)) = max(a(c <= min(a, b)), b(c <= min(a, b)));
    e = mod(x - p, 256);
end

function x = unmed(e)
    [h, w] = size(e); x = zeros(h, w);
    for i = 1:h
        for j = 1:w
            if j > 1, a = x(i, j-1); else, a = 0; end
            if i > 1, b = x(i-1, j); else, b = 0; end
            if i > 1 && j > 1, c = x(i-1, j-1); else, c = 0; end
            if c >= max(a, b), p = min(a, b); elseif c <= min(a, b), p = max(a, b); else, p = a + b - c; end
            x(i, j) = mod(e(i, j) + p, 256);
        end
    end
end
