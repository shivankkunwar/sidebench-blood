// Native macOS PDF (CoreGraphics CGPDFDocument) and extended image (ImageIO: HEIC/AVIF/TIFF/etc.)
// rasterizer. On Linux and Windows these compile to clean zero-cost stubs.
#include <stdint.h>
#include <stddef.h>
#include <string.h>

#ifdef __APPLE__
#include <CoreFoundation/CoreFoundation.h>
#include <CoreGraphics/CoreGraphics.h>
#include <ImageIO/ImageIO.h>

static CFURLRef url_from_utf8(const uint8_t *ptr, uint64_t len) {
    if (!ptr || len == 0) return NULL;
    return CFURLCreateFromFileSystemRepresentation(kCFAllocatorDefault, ptr, (CFIndex)len, false);
}

int32_t sidebench_pdf_pages_mac(const uint8_t *path_ptr, uint64_t path_len) {
    CFURLRef url = url_from_utf8(path_ptr, path_len);
    if (!url) return 0;
    CGPDFDocumentRef doc = CGPDFDocumentCreateWithURL(url);
    CFRelease(url);
    if (!doc) return 0;
    int32_t pages = (int32_t)CGPDFDocumentGetNumberOfPages(doc);
    CGPDFDocumentRelease(doc);
    return pages;
}

// Render 1-based `page` of a PDF into straight RGBA8 (white page backdrop).
// Returns bytes written (>0), or 0 on error. Writes pixel width/height into out_wh[0..1].
int64_t sidebench_pdf_render_mac(
    const uint8_t *path_ptr, uint64_t path_len,
    int32_t page, int32_t max_dim,
    uint32_t *out_wh, uint64_t out_wh_len,
    uint8_t *out_rgba, uint64_t out_cap
) {
    if (!out_wh || out_wh_len < 2 || !out_rgba || max_dim < 64) return 0;
    CFURLRef url = url_from_utf8(path_ptr, path_len);
    if (!url) return 0;
    CGPDFDocumentRef doc = CGPDFDocumentCreateWithURL(url);
    CFRelease(url);
    if (!doc) return 0;
    size_t count = CGPDFDocumentGetNumberOfPages(doc);
    if (count == 0 || page < 1 || (size_t)page > count) {
        CGPDFDocumentRelease(doc);
        return 0;
    }
    CGPDFPageRef pg = CGPDFDocumentGetPage(doc, (size_t)page);
    if (!pg) { CGPDFDocumentRelease(doc); return 0; }
    CGRect box = CGPDFPageGetBoxRect(pg, kCGPDFCropBox);
    if (box.size.width <= 0.0 || box.size.height <= 0.0) {
        box = CGPDFPageGetBoxRect(pg, kCGPDFMediaBox);
    }
    int rot = CGPDFPageGetRotationAngle(pg) % 360;
    if (rot < 0) rot += 360;
    double bw = (rot == 90 || rot == 270) ? box.size.height : box.size.width;
    double bh = (rot == 90 || rot == 270) ? box.size.width : box.size.height;
    if (bw <= 0.0 || bh <= 0.0) { CGPDFDocumentRelease(doc); return 0; }

    double scale = 2.0; // Retina-crisp 144 DPI default
    if (bw * scale > (double)max_dim) scale = (double)max_dim / bw;
    if (bh * scale > (double)max_dim) scale = (double)max_dim / bh;
    uint32_t w = (uint32_t)(bw * scale + 0.5);
    uint32_t h = (uint32_t)(bh * scale + 0.5);
    if (w < 1) w = 1;
    if (h < 1) h = 1;
    uint64_t need = (uint64_t)w * (uint64_t)h * 4u;
    if (need > out_cap) {
        CGPDFDocumentRelease(doc);
        return -(int64_t)need;
    }

    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx = CGBitmapContextCreate(
        out_rgba, w, h, 8, (size_t)w * 4u, cs,
        kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big
    );
    CGColorSpaceRelease(cs);
    if (!ctx) { CGPDFDocumentRelease(doc); return 0; }

    // Solid white page background.
    CGContextSetRGBFillColor(ctx, 1.0, 1.0, 1.0, 1.0);
    CGContextFillRect(ctx, CGRectMake(0, 0, (CGFloat)w, (CGFloat)h));

    // Scale first because CGPDFPageGetDrawingTransform only scales down, never up.
    CGContextScaleCTM(ctx, (CGFloat)w / (CGFloat)bw, (CGFloat)h / (CGFloat)bh);
    CGAffineTransform xf = CGPDFPageGetDrawingTransform(
        pg, kCGPDFCropBox, CGRectMake(0, 0, (CGFloat)bw, (CGFloat)bh), 0, true
    );
    CGContextConcatCTM(ctx, xf);
    CGContextSetInterpolationQuality(ctx, kCGInterpolationHigh);
    CGContextDrawPDFPage(ctx, pg);
    CGContextRelease(ctx);
    CGPDFDocumentRelease(doc);

    out_wh[0] = w;
    out_wh[1] = h;
    return (int64_t)need;
}

// Decode any ImageIO-supported format (HEIC, AVIF, TIFF, ICNS, PSD, etc.) to straight RGBA8.
int64_t sidebench_image_decode_mac(
    const uint8_t *path_ptr, uint64_t path_len,
    int32_t max_dim,
    uint32_t *out_wh, uint64_t out_wh_len,
    uint8_t *out_rgba, uint64_t out_cap
) {
    if (!out_wh || out_wh_len < 4 || !out_rgba || max_dim < 64) return 0;
    CFURLRef url = url_from_utf8(path_ptr, path_len);
    if (!url) return 0;
    CGImageSourceRef src = CGImageSourceCreateWithURL(url, NULL);
    CFRelease(url);
    if (!src) return 0;
    CGImageRef img = CGImageSourceCreateImageAtIndex(src, 0, NULL);
    CFRelease(src);
    if (!img) return 0;
    size_t ow = CGImageGetWidth(img);
    size_t oh = CGImageGetHeight(img);
    if (ow == 0 || oh == 0) { CGImageRelease(img); return 0; }
    double scale = 1.0;
    if ((double)ow > (double)max_dim) scale = (double)max_dim / (double)ow;
    if ((double)oh * scale > (double)max_dim) scale = (double)max_dim / (double)oh;
    uint32_t w = (uint32_t)((double)ow * scale + 0.5);
    uint32_t h = (uint32_t)((double)oh * scale + 0.5);
    if (w < 1) w = 1;
    if (h < 1) h = 1;
    uint64_t need = (uint64_t)w * (uint64_t)h * 4u;
    if (need > out_cap) {
        CGImageRelease(img);
        return -(int64_t)need;
    }

    memset(out_rgba, 0, (size_t)need);
    CGColorSpaceRef cs = CGColorSpaceCreateDeviceRGB();
    CGContextRef ctx = CGBitmapContextCreate(
        out_rgba, w, h, 8, (size_t)w * 4u, cs,
        kCGImageAlphaPremultipliedLast | kCGBitmapByteOrder32Big
    );
    CGColorSpaceRelease(cs);
    if (!ctx) { CGImageRelease(img); return 0; }
    CGContextSetInterpolationQuality(ctx, kCGInterpolationHigh);
    CGContextDrawImage(ctx, CGRectMake(0, 0, (CGFloat)w, (CGFloat)h), img);
    CGContextRelease(ctx);
    CGImageRelease(img);

    // Unpremultiply so pkg/ui receives straight RGBA8.
    for (uint64_t i = 0; i < need; i += 4u) {
        uint8_t a = out_rgba[i + 3u];
        if (a > 0 && a < 255) {
            out_rgba[i]     = (uint8_t)(((uint32_t)out_rgba[i]     * 255u + a / 2u) / a);
            out_rgba[i + 1] = (uint8_t)(((uint32_t)out_rgba[i + 1] * 255u + a / 2u) / a);
            out_rgba[i + 2] = (uint8_t)(((uint32_t)out_rgba[i + 2] * 255u + a / 2u) / a);
        }
    }
    out_wh[0] = w;
    out_wh[1] = h;
    out_wh[2] = (uint32_t)ow;
    out_wh[3] = (uint32_t)oh;
    return (int64_t)need;
}
#else
int32_t sidebench_pdf_pages_mac(const uint8_t *path_ptr, uint64_t path_len) {
    (void)path_ptr; (void)path_len; return 0;
}
int64_t sidebench_pdf_render_mac(
    const uint8_t *path_ptr, uint64_t path_len,
    int32_t page, int32_t max_dim,
    uint32_t *out_wh, uint64_t out_wh_len,
    uint8_t *out_rgba, uint64_t out_cap
) {
    (void)path_ptr; (void)path_len; (void)page; (void)max_dim;
    (void)out_wh; (void)out_wh_len; (void)out_rgba; (void)out_cap; return 0;
}
int64_t sidebench_image_decode_mac(
    const uint8_t *path_ptr, uint64_t path_len,
    int32_t max_dim,
    uint32_t *out_wh, uint64_t out_wh_len,
    uint8_t *out_rgba, uint64_t out_cap
) {
    (void)path_ptr; (void)path_len; (void)max_dim;
    (void)out_wh; (void)out_wh_len; (void)out_rgba; (void)out_cap; return 0;
}
#endif
