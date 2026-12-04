function T = accel_train_tables(imgRoot, outDir)
%ACCEL_TRAIN_TABLES  Build the fixed (ROM) canonical Huffman tables of the accelerator.
%   Trained on the TRAINING half of the dataset only: images 1..15 (sorted by name) of every category.
%   One table pair (V = run values, C = run lengths) per predictor mode, pooled over quantizer steps 1,3,4
%   (closed-loop quantizer; separate tables per step were tested and overfit the training half).
%   Every symbol gets a code (add-one smoothing) and code lengths are limited to 15 bits (MAX_CODE_W).
%   Writes tables.mat and ROM files rom_<mode>_<V|C>.hex (one line per symbol: length(2 hex) code(4 hex)).
    cats = {'textured','blobs','high_frequency','medical','qr_barcodes','natural','gradients_noise'};
    fV = zeros(256, 2); fC = zeros(256, 2);
    for c = 1:numel(cats)
        files = dir(fullfile(imgRoot, cats{c}, '*.png'));
        [~, o] = sort({files.name}); files = files(o);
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
    names = {'nopred', 'dpcm'};
    for m = 1:2
        T.mode(m).Vlen  = limited_lengths(fV(:, m), 15);
        T.mode(m).Clen  = limited_lengths(fC(:, m), 15);
        T.mode(m).Vcode = canonical_codes(T.mode(m).Vlen);
        T.mode(m).Ccode = canonical_codes(T.mode(m).Clen);
        write_rom(fullfile(outDir, sprintf('rom_%s_V.hex', names{m})), T.mode(m).Vlen, T.mode(m).Vcode);
        write_rom(fullfile(outDir, sprintf('rom_%s_C.hex', names{m})), T.mode(m).Clen, T.mode(m).Ccode);
    end
    T.trainedOn = 'images 1..15 of each category (105 images), steps 1,3,4 (closed loop), max 15 bits';
    save(fullfile(outDir, 'tables.mat'), 'T');
end

function L = limited_lengths(f, maxLen)
    f = f + 1;                                   % every symbol must be codable
    fl = 0;
    while true
        L = huff_code_lengths(max(f, fl));
        if max(L) <= maxLen, return; end
        fl = max(2 * fl, sum(f) / 2^(maxLen - 2));    % raise rare symbols until the tree is shallow enough
    end
end

function write_rom(fn, L, code)
    fid = fopen(fn, 'w');
    for s = 1:numel(L), fprintf(fid, '%02X%04X\n', L(s), code(s)); end
    fclose(fid);
end
