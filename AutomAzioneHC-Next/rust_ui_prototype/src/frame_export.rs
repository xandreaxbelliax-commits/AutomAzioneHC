use std::{path::Path, sync::Arc};
use image::RgbaImage;
use serde_json::Value;
use crate::{image_export, layer_style_engine};

pub struct FrameRaster {
    pub number: usize,
    pub pixels: Arc<RgbaImage>,
    pub offset: (f32,f32),
    pub opacity: f32,
    pub effects: Value,
}

pub fn render(frame: &FrameRaster, size: (u32,u32)) -> Result<RgbaImage,String> {
    let styled=layer_style_engine::render_layer_styles(&frame.pixels,&frame.effects)?;
    let (pixels,offset)=if let Some((ref pixels,padding))=styled {
        (pixels,(frame.offset.0-padding as f32,frame.offset.1-padding as f32))
    } else { (frame.pixels.as_ref(),frame.offset) };
    image_export::composite_rgba(size,&[image_export::RasterLayer {
        pixels, offset, visible:true, opacity:frame.opacity,
    }])
}

pub fn write_pngs(frames: &[FrameRaster], size: (u32,u32), folder: &Path) -> Result<usize,String> {
    let paths: Vec<_>=frames.iter().map(|f| folder.join(format!("frame_{:08}.png",f.number+1))).collect();
    if let Some(path)=paths.iter().find(|p| p.exists()) {
        return Err(format!("Il file esiste già: {}. Scegli una cartella vuota.",path.display()));
    }
    for (frame,path) in frames.iter().zip(paths) {
        let pixels=render(frame,size)?;
        let file=std::fs::OpenOptions::new().write(true).create_new(true).open(&path)
            .map_err(|e|format!("{}: {e}",path.display()))?;
        let mut writer=std::io::BufWriter::new(file);
        if let Err(e)=image::DynamicImage::ImageRgba8(pixels).write_to(&mut writer,image::ImageFormat::Png) {
            drop(writer);
            let _=std::fs::remove_file(&path);
            return Err(format!("{}: {e}",path.display()));
        }
    }
    Ok(frames.len())
}

pub fn write_gif(frames: &[FrameRaster], size: (u32,u32), fps: f32, path: &Path) -> Result<usize,String> {
    use image::codecs::gif::{GifEncoder, Repeat};
    use std::io::Write;
    if frames.is_empty() || size.0 == 0 || size.1 == 0 || size.0 > 65535 || size.1 > 65535 {
        return Err("Dimensioni o frame GIF non validi.".into());
    }
    let file=std::fs::OpenOptions::new().write(true).create_new(true).open(path)
        .map_err(|e|format!("{}: {e}. Scegli un nome di file nuovo.",path.display()))?;
    let result=(|| {
        let mut writer=std::io::BufWriter::new(file);
        {
            let mut encoder=GifEncoder::new(&mut writer);
            encoder.set_repeat(Repeat::Infinite).map_err(|e|e.to_string())?;
            let rate=if fps.is_finite() { fps.clamp(1.0,100.0) } else { 25.0 };
            let delay=image::Delay::from_numer_denom_ms(100_000, (rate * 100.0).round() as u32);
            for frame in frames {
                let pixels=render(frame,size)?;
                encoder.encode_frame(image::Frame::from_parts(pixels,0,0,delay)).map_err(|e|e.to_string())?;
            }
        }
        writer.flush().map_err(|e|e.to_string())
    })();
    if let Err(error)=result {
        let _=std::fs::remove_file(path);
        return Err(error);
    }
    Ok(frames.len())
}

// Used after the native save dialog has confirmed the destination. Encode
// beside the destination first so a failed export cannot destroy an old file.
pub fn write_gif_replacing(frames: &[FrameRaster], size: (u32,u32), fps: f32, path: &Path) -> Result<usize,String> {
    static NEXT_TEMP: std::sync::atomic::AtomicU64 = std::sync::atomic::AtomicU64::new(0);
    let name = path.file_name().unwrap_or_default().to_string_lossy();
    let temporary = path.with_file_name(format!(".{name}-{}-{}.tmp", std::process::id(),
        NEXT_TEMP.fetch_add(1, std::sync::atomic::Ordering::Relaxed)));
    let count = write_gif(frames, size, fps, &temporary)?;
    if let Err(error) = std::fs::rename(&temporary, path) {
        let _ = std::fs::remove_file(&temporary);
        return Err(format!("{}: {error}", path.display()));
    }
    Ok(count)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn frame_render_preserves_offsets_opacity_and_transparency() {
        let f=FrameRaster {number:0,pixels:Arc::new(RgbaImage::from_pixel(1,1,image::Rgba([200,30,20,255]))),
            offset:(1.0,0.0),opacity:0.5,effects:Value::Null};
        let image=render(&f,(3,1)).unwrap();
        assert_eq!(image.get_pixel(0,0)[3],0);
        assert_eq!(image.get_pixel(1,0)[0],200);
        assert!((image.get_pixel(1,0)[3] as i16-128).abs()<=1);
    }

    #[test]
    fn gif_exports_frames_in_order_without_overwriting() {
        use image::AnimationDecoder;
        let path=std::env::temp_dir().join(format!("aahc-gif-test-{}.gif",std::process::id()));
        let frames:Vec<_>=[image::Rgba([255,0,0,255]),image::Rgba([0,255,0,255])].into_iter().enumerate()
            .map(|(number,color)|FrameRaster {number,pixels:Arc::new(RgbaImage::from_pixel(2,2,color)),offset:(0.0,0.0),opacity:1.0,effects:Value::Null}).collect();
        assert_eq!(write_gif(&frames,(2,2),25.0,&path).unwrap(),2);
        assert!(write_gif(&frames,(2,2),25.0,&path).is_err());
        let decoder=image::codecs::gif::GifDecoder::new(std::io::BufReader::new(std::fs::File::open(&path).unwrap())).unwrap();
        let decoded=decoder.into_frames().collect_frames().unwrap();
        assert_eq!(decoded.len(),2);
        assert_eq!(decoded[0].buffer().get_pixel(0,0)[0],255);
        assert_eq!(decoded[1].buffer().get_pixel(0,0)[1],255);
        std::fs::remove_file(path).unwrap();
    }

    #[test]
    fn gif_replacement_keeps_old_file_on_failure_and_writes_all_frames() {
        use image::AnimationDecoder;
        let path=std::env::temp_dir().join(format!("aahc-gif-replace-test-{}.gif",std::process::id()));
        std::fs::write(&path, b"old content").unwrap();
        assert!(write_gif_replacing(&[],(2,2),25.0,&path).is_err());
        assert_eq!(std::fs::read(&path).unwrap(), b"old content");
        let frames:Vec<_>=[image::Rgba([255,0,0,255]),image::Rgba([0,255,0,255])].into_iter().enumerate()
            .map(|(number,color)|FrameRaster {number,pixels:Arc::new(RgbaImage::from_pixel(2,2,color)),offset:(0.0,0.0),opacity:1.0,effects:Value::Null}).collect();
        assert_eq!(write_gif_replacing(&frames,(2,2),25.0,&path).unwrap(),2);
        let decoder=image::codecs::gif::GifDecoder::new(std::io::BufReader::new(std::fs::File::open(&path).unwrap())).unwrap();
        assert_eq!(decoder.into_frames().collect_frames().unwrap().len(),2);
        std::fs::remove_file(path).unwrap();
    }
}
