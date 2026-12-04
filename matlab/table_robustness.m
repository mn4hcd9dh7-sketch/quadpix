function table_robustness()
%TABLE_ROBUSTNESS  How well do the fixed (ROM) Huffman tables work on images they never saw,
%   and when does the DPCM predictor help?
%   1) Rebuilds the training histograms behind the ROM tables -> results/table_train_hist.csv
%   2) For every image in ../images_random/*/ and the dataset's test half (images 16..30),
%      modes lossless, step 3 and step 4 (closed loop), predictor off and on:
%        fixed    = bytes with the ROM tables (= numel(quadpix_encode(...)), computed from code lengths)
%        perimage = bytes with a Huffman table built from that image's own symbols
%                   + 256 bytes to send the two tables' code lengths in the header
%      -> results/table_robustness.csv
    here = fileparts(mfilename('fullpath'));
    addpath(fullfile(here, 'accel'), fullfile(here, 'codecs'));
    root = fileparts(here);
    S = load(fullfile(here, 'accel', 'tables.mat')); T = S.T;
    cats = {'textured','blobs','high_frequency','medical','qr_barcodes','natural','gradients_noise'};

    % ---------- 1) training histograms (same loop as accel_train_tables) ----------
    fV = zeros(256, 2); fC = zeros(256, 2);
    for c = 1:numel(cats)
        files = sorted_png(fullfile(root, 'images', cats{c}));
        for k = 1:15
            img = imread(fullfile(files(k).folder, files(k).name));
            for pred = 0:1
                for step = [1 3 4]
                    [vals, cnt] = quadpix_symbols(img, pred, step);
                    fV(:, pred+1) = fV(:, pred+1) + accumarray(vals(:) + 1, 1, [256 1]);
                    fC(:, pred+1) = fC(:, pred+1) + accumarray(cnt(:), 1, [256 1]);
                end
            end
        end
    end
    sym = (0:255)';
    H = table(sym, fV(:,1), fV(:,2), fC(:,1), fC(:,2), ...
        T.mode(1).Vlen(:), T.mode(2).Vlen(:), T.mode(1).Clen(:), T.mode(2).Clen(:), ...
        'VariableNames', {'symbol','V_count_nopred','V_count_dpcm','C_count_nopred','C_count_dpcm', ...
                          'V_len_nopred','V_len_dpcm','C_len_nopred','C_len_dpcm'});
    writetable(H, fullfile(root, 'results', 'table_train_hist.csv'));
    fprintf('max code length: V %d/%d, C %d/%d\n', max(T.mode(1).Vlen), max(T.mode(2).Vlen), max(T.mode(1).Clen), max(T.mode(2).Clen));

    % ---------- 2) test images ----------
    list = {};
    for g = {'real', 'synthetic'}
        f = sorted_png(fullfile(root, 'images_random', g{1}));
        for k = 1:numel(f), list(end+1, :) = {g{1}, fullfile(f(k).folder, f(k).name), f(k).name}; end %#ok<AGROW>
    end
    for c = 1:numel(cats)
        f = sorted_png(fullfile(root, 'images', cats{c}));
        for k = 16:numel(f), list(end+1, :) = {['test_' cats{c}], fullfile(f(k).folder, f(k).name), f(k).name}; end %#ok<AGROW>
    end

    rows = {};
    checked = false;
    for i = 1:size(list, 1)
        img = imread(list{i, 2});
        if size(img, 3) > 1, img = rgb2gray(img); end
        [h, w] = size(img);
        for step = [1 3 4]
            for pred = 0:1
                [vals, cnt] = quadpix_symbols(img, pred, step);
                t = T.mode(pred + 1);
                fixedBits = sum(t.Vlen(vals + 1)) + sum(t.Clen(cnt));
                fixedB = 8 + ceil(fixedBits / 8);
                if ~checked                                  % sanity: matches the bit-exact encoder
                    b = quadpix_encode(img, pred, step, T);
                    assert(numel(b) == fixedB, 'byte count mismatch');
                    checked = true;
                end
                hv = accumarray(vals(:) + 1, 1, [256 1]);
                hc = accumarray(cnt(:), 1, [256 1]);
                own = sum(hv .* huff_code_lengths(hv)) + sum(hc .* huff_code_lengths(hc));
                ownB = 8 + 256 + ceil(own / 8);
                rows(end+1, :) = {list{i,1}, list{i,3}, w, h, step, pred, numel(vals), fixedB, ownB, w*h + 8, ...
                                  max(t.Vlen(vals + 1))}; %#ok<AGROW>
            end
        end
        if mod(i, 10) == 0, fprintf('%d / %d images\n', i, size(list, 1)); end
    end
    R = cell2table(rows, 'VariableNames', {'Group','Image','W','H','Step','Pred','Runs', ...
        'FixedBytes','PerImageBytes','RawBytes','LongestVcodeUsed'});
    writetable(R, fullfile(root, 'results', 'table_robustness.csv'));
    fprintf('done: %d rows\n', height(R));
end

function f = sorted_png(d)
    f = dir(fullfile(d, '*.png'));
    [~, o] = sort({f.name}); f = f(o);
end
