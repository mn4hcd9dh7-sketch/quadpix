%% Accelerator codec study: compression, error and encode/decode time on all 210 images
% Codec = bit-exact golden model in ./accel (quantizer -> DPCM -> RLE -> fixed-table Huffman).
% Configurations: predictor off/on  x  quantizer step 1 (lossless), 3 (max error 1), 4 (max error 2), closed loop.
% Tables are trained on images 1..15 of each category; images 16..30 are the TEST half (column Split).
%
% Time is reported two ways:
%   SW  : MATLAB golden model on this PC (one run each; the decoder is a bit-serial loop, so it is slow)
%   HW  : cycle model of the planned RTL at 200 MHz:
%         encoder 1 pixel/clock                      -> cycles = pixels + 16 (pipeline fill)
%         decoder 1 Huffman symbol/clock, 2 per run,
%                 run expansion 1 pixel/clock        -> cycles = max(pixels, 2*runs) + 16
%         (a model until the RTL is simulated)
% Output: ../results/accel_per_image.csv, ../results/accel_summary.csv

clear; clc;
here = fileparts(mfilename('fullpath'));
addpath(fullfile(here, 'codecs'), fullfile(here, 'accel'));
imgRoot = fullfile(here, '..', 'images'); outDir = fullfile(here, '..', 'results');
categories = {'textured','blobs','high_frequency','medical','qr_barcodes','natural','gradients_noise'};
fclk = 200e6;
hasIPT = license('test', 'image_toolbox') && exist('ssim', 'file') > 0;

T = accel_train_tables(imgRoot, fullfile(here, 'accel'));
fprintf('Tables trained (%s). Longest codes: V %d/%d bits, C %d/%d bits\n', T.trainedOn, ...
    max(T.mode(1).Vlen), max(T.mode(2).Vlen), max(T.mode(1).Clen), max(T.mode(2).Clen));

cfgs = [0 1; 1 1; 0 3; 1 3; 0 4; 1 4];          % [pred step]
rows = {};
for c = 1:numel(categories)
    files = dir(fullfile(imgRoot, categories{c}, '*.png'));
    [~, o] = sort({files.name}); files = files(o);
    for k = 1:numel(files)
        img = imread(fullfile(files(k).folder, files(k).name));
        n = numel(img); split = "train"; if k > 15, split = "test"; end
        for g = 1:size(cfgs, 1)
            pred = cfgs(g, 1); step = cfgs(g, 2);
            t0 = tic; [bytes, info] = quadpix_encode(img, pred, step, T); encMs = toc(t0) * 1000;
            t0 = tic; rec = quadpix_decode(bytes, T);                        decMs = toc(t0) * 1000;
            e = double(rec) - double(img);
            maxErr = max(abs(e(:)));
            if step == 1, assert(maxErr == 0, 'lossless mode not lossless: %s', files(k).name);
            else,         assert(maxErr <= floor(step / 2), 'error bound broken: %s', files(k).name); end
            mse = mean(e(:).^2);
            if mse == 0, p = Inf; else, p = 10 * log10(255^2 / mse); end
            if hasIPT, s = ssim(rec, img); else, s = NaN; end
            encCyc = n + 16; decCyc = max(n, 2 * info.runs) + 16;
            name = sprintf('%s step %d', ternary(pred, 'DPCM', 'no pred'), step);
            rows(end+1, :) = {categories{c}, files(k).name, split, name, pred, step, n, numel(bytes), ...
                n / numel(bytes), 8 * numel(bytes) / n, 100 * (1 - numel(bytes) / n), ...
                mse, mean(abs(e(:))), maxErr, p, s, encMs, decMs, ...
                encCyc, decCyc, 1000 * encCyc / fclk, 1000 * decCyc / fclk, info.runs}; %#ok<AGROW>
        end
    end
    fprintf('%s done\n', categories{c});
end
A = cell2table(rows, 'VariableNames', {'Category','Image','Split','Config','Pred','Step','OrigBytes','CompBytes', ...
    'CR','BPP','SavedPct','MSE','MAE','MaxErr','PSNR_dB','SSIM','SW_Encode_ms','SW_Decode_ms', ...
    'HW_Encode_cycles','HW_Decode_cycles','HW_Encode_ms','HW_Decode_ms','Runs'});
A.Category = categorical(A.Category, categories);
writetable(A, fullfile(outDir, 'accel_per_image.csv'));

% summary per category and configuration: total ratio (sum orig / sum compressed) and mean of the rest
S = groupsummary(A, {'Category','Config'}, 'mean', {'CR','MSE','MAE','MaxErr','SSIM','SW_Encode_ms','SW_Decode_ms','HW_Encode_ms','HW_Decode_ms'});
G = groupsummary(A, {'Category','Config'}, 'sum', {'OrigBytes','CompBytes'});
S.total_CR = G.sum_OrigBytes ./ G.sum_CompBytes;
At = A(A.Split == "test", :);
Gt = groupsummary(At, {'Category','Config'}, 'sum', {'OrigBytes','CompBytes'});
S.test_total_CR = Gt.sum_OrigBytes ./ Gt.sum_CompBytes;
writetable(S, fullfile(outDir, 'accel_summary.csv'));

fprintf('\nTotal compression ratio, all images (test half only in brackets):\n%-16s', '');
cn = unique(A.Config, 'stable'); fprintf('%22s', cn{:}); fprintf('\n');
for c = 1:numel(categories)
    fprintf('%-16s', categories{c});
    for g = 1:numel(cn)
        i = S.Category == categories{c} & strcmp(S.Config, cn{g});
        fprintf('%13.2f (%6.2f)', S.total_CR(i), S.test_total_CR(i));
    end
    fprintf('\n');
end
fprintf('\nAll 210: '); for g = 1:numel(cn), i = strcmp(A.Config, cn{g}); fprintf('%s %.2f | ', cn{g}, sum(A.OrigBytes(i)) / sum(A.CompBytes(i))); end
fprintf('\nHW model @200 MHz, 1920x1080: encode %.2f ms; decode %.2f-%.2f ms\n', min(A.HW_Encode_ms), min(A.HW_Decode_ms), max(A.HW_Decode_ms));

function s = ternary(c, a, b), if c, s = a; else, s = b; end, end
