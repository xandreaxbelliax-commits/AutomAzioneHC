use std::sync::{Mutex, OnceLock, mpsc};
use eframe::wgpu;

const SHADER:&str=r#"
@group(0) @binding(0) var<storage,read> ink:array<u32>;
@group(0) @binding(1) var<storage,read_write> result:array<f32>;
fn sample_ink(i:u32, j:u32)->f32 {
    return f32((ink[i+j/4u]>>((j%4u)*8u))&255u)/255.;
}
@compute @workgroup_size(64)
fn main(@builtin(global_invocation_id) id:vec3<u32>){
    if id.x>=arrayLength(&result){return;}
    let i=id.x*3u;
    let n=ink[i+2u]>>8u;
    let center=sample_ink(i,4u);
    var total=0.;
    for(var y=0u;y<n;y++){
        let v=(f32(y)+0.5)/f32(n)-0.5;
        let dy=select(0u,6u,v>0.);
        for(var x=0u;x<n;x++){
            let u=(f32(x)+0.5)/f32(n)-0.5;
            let dx=select(0u,2u,u>0.);
            let a=mix(center,sample_ink(i,3u+dx),abs(u));
            let b=mix(sample_ink(i,dy+1u),sample_ink(i,dy+dx),abs(u));
            let z=mix(a,b,abs(v));
            total+=smoothstep(0.31,0.69,z);
        }
    }
    result[id.x]=total/f32(n*n);
}
"#;
struct State {
    device: eframe::wgpu::Device,
    queue: eframe::wgpu::Queue,
    pipeline: eframe::wgpu::ComputePipeline,
    adapter_name: String,
    max_storage_binding: usize,
}

static VULKAN_STATE: OnceLock<Result<Mutex<State>, String>> = OnceLock::new();

fn create_vulkan_state() -> Result<Mutex<State>, String> {
    use eframe::wgpu;

    let instance = wgpu::Instance::new(wgpu::InstanceDescriptor {
        backends: wgpu::Backends::VULKAN,
        ..wgpu::InstanceDescriptor::new_without_display_handle()
    });
    let adapter = pollster::block_on(instance.request_adapter(&wgpu::RequestAdapterOptions {
        power_preference: wgpu::PowerPreference::HighPerformance,
        force_fallback_adapter: false,
        compatible_surface: None,
        ..Default::default()
    }))
    .map_err(|error| format!("adapter Vulkan non disponibile: {error}"))?;
    let adapter_name = adapter.get_info().name;
    let (device, queue) = pollster::block_on(adapter.request_device(&wgpu::DeviceDescriptor {
        label: Some("AutomAzioneHC Frame edges Vulkan"),
        required_features: wgpu::Features::empty(),
        required_limits: wgpu::Limits::downlevel_defaults(),
        memory_hints: wgpu::MemoryHints::Performance,
        ..Default::default()
    }))
    .map_err(|error| format!("device Vulkan non disponibile: {error}"))?;

    let error_scope = device.push_error_scope(wgpu::ErrorFilter::Validation);
    let shader = device.create_shader_module(wgpu::ShaderModuleDescriptor {
        label: Some("AutomAzioneHC Frame edges WGSL"),
        source: wgpu::ShaderSource::Wgsl(SHADER.into()),
    });
    let pipeline = device.create_compute_pipeline(&wgpu::ComputePipelineDescriptor {
        label: Some("AutomAzioneHC Frame edges pipeline"),
        layout: None,
        module: &shader,
        entry_point: Some("main"),
        compilation_options: Default::default(),
        cache: None,
    });
    if let Some(error) = pollster::block_on(error_scope.pop()) {
        return Err(format!(
            "compilazione shader cornice non riuscita: {error}"
        ));
    }
    let max_storage_binding = device.limits().max_storage_buffer_binding_size as usize;
    Ok(Mutex::new(State {
        device,
        queue,
        pipeline,
        adapter_name,
        max_storage_binding,
    }))
}


fn gpu(data:&[u32])->Result<Vec<f32>,String>{
    let state=VULKAN_STATE.get_or_init(create_vulkan_state).as_ref().map_err(Clone::clone)?.lock().map_err(|e|e.to_string())?;
    let device=&state.device;
    let count=data.len()/3;
    if count==0 || count>65535*64 || data.len()*4>state.max_storage_binding {return Err("frame buffer limit".into());}
    let buffer=|size,usage|device.create_buffer(&wgpu::BufferDescriptor{label:Some("Frame edges"),size,usage,mapped_at_creation:false});
    use wgpu::BufferUsages as B;
    let len=count as u64*4;
    let input=buffer(len*3,B::STORAGE|B::COPY_DST);
    let output=buffer(len,B::STORAGE|B::COPY_SRC);
    let read=buffer(len,B::COPY_DST|B::MAP_READ);
    let bytes:Vec<u8>=data.iter().flat_map(|x|x.to_le_bytes()).collect();
    state.queue.write_buffer(&input,0,&bytes);
    let group=device.create_bind_group(&wgpu::BindGroupDescriptor{
        label:None,layout:&state.pipeline.get_bind_group_layout(0),
        entries:&[wgpu::BindGroupEntry{binding:0,resource:input.as_entire_binding()},
            wgpu::BindGroupEntry{binding:1,resource:output.as_entire_binding()}]});
    let mut enc=device.create_command_encoder(&Default::default());
    {
        let mut pass=enc.begin_compute_pass(&wgpu::ComputePassDescriptor{label:None,timestamp_writes:None});
        pass.set_pipeline(&state.pipeline);
        pass.set_bind_group(0,&group,&[]);
        pass.dispatch_workgroups(count.div_ceil(64) as u32,1,1);
    }
    enc.copy_buffer_to_buffer(&output,0,&read,0,len);
    state.queue.submit([enc.finish()]);
    let slice=read.slice(..);
    let (tx,rx)=mpsc::channel();
    slice.map_async(wgpu::MapMode::Read,move |r|{let _=tx.send(r);});
    device.poll(wgpu::PollType::Wait{submission_index:None,timeout:Some(std::time::Duration::from_secs(8))}).map_err(|e|e.to_string())?;
    rx.recv_timeout(std::time::Duration::from_secs(1)).map_err(|e|e.to_string())?.map_err(|e|e.to_string())?;
    let mapped=slice.get_mapped_range().map_err(|e|e.to_string())?;
    Ok(mapped.chunks_exact(4).map(|p|f32::from_le_bytes(p.try_into().unwrap())).collect())
}

fn cpu(p:&[u32])->f32{
    let get=|j:usize|((p[j/4]>>((j%4)*8))&255) as f32/255.;
    let n=p[2]>>8;
    let mut total=0.;
    for y in 0..n {
        let v=(y as f32+0.5)/n as f32-0.5;
        let dy=if v>0. {6}else{0};
        for x in 0..n {
            let u=(x as f32+0.5)/n as f32-0.5;
            let dx=if u>0. {2}else{0};
            let a=get(4)+(get(3+dx)-get(4))*u.abs();
            let b=get(dy+1)+(get(dy+dx)-get(dy+1))*u.abs();
            let z=((a+(b-a)*v.abs()-0.31)/0.38).clamp(0.,1.);
            total+=z*z*(3.-2.*z);
        }
    }
    total/(n*n) as f32
}

// Only send mixed neighbourhoods. Keep both sides of the alpha boundary separate.
pub(super) fn round_edges(coverage:&mut [f32],field:&[u16],w:usize,n:u32){
    let source=coverage.to_vec();
    let mut jobs=Vec::new();
    let mut indices=Vec::new();
    for (i,&center) in source.iter().enumerate(){
        if field[i]&0x7fff>750 {continue;}
        let mut p=[0u32,0,n<<8];
        let (mut lo,mut hi)=(center,center);
        for k in 0..9 {
            let dx=(k%3) as isize-1;
            let j=i.wrapping_add_signed((k as isize/3-1)*w as isize+dx);
            let z=if (i%w).wrapping_add_signed(dx)<w && j<field.len() && (field[i]^field[j])&0x8000==0 {source[j]} else {center};
            lo=lo.min(z);hi=hi.max(z);
            p[k/4]|=((z.clamp(0.,1.)*255.).round() as u32)<<((k%4)*8);
        }
        if hi-lo>0.18 {indices.push((i,((hi-lo-0.18)*1.6).min(1.)));jobs.extend(p);}
        if indices.len()==524288 {
            resolve(coverage,&jobs,&indices);
            indices.clear();
            jobs.clear();
        }
    }
    resolve(coverage,&jobs,&indices);
}

fn resolve(coverage:&mut [f32],batch:&[u32],ids:&[(usize,f32)]){
        let result=if ids.len()>=4096 {gpu(batch).ok()}else{None};
        for (k,&(i,weight)) in ids.iter().enumerate(){
            let value=result.as_ref().map_or_else(||cpu(&batch[3*k..]),|v|v[k]);
            coverage[i]+=(value-coverage[i])*weight;
        }
}

#[test]
#[ignore="Requires Vulkan"]
fn compare_rounded_vulkan(){
    let jobs:Vec<u32>=(0u32..131072).flat_map(|i|[i.wrapping_mul(2654435761),i.wrapping_mul(747796405),(i&255)|(8<<8)]).collect();
    let run=|gpu_on| if gpu_on {gpu(&jobs).unwrap()}else{jobs.chunks_exact(3).map(cpu).collect()};
    let _=run(true);
    let now=std::time::Instant::now();
    let actual=run(true);
    let ms=now.elapsed();
    let now=std::time::Instant::now();
    let expected=run(false);
    println!("{} GPU {:?} CPU {:?}",VULKAN_STATE.get().unwrap().as_ref().unwrap().lock().unwrap().adapter_name,ms,now.elapsed());
    for (x,y) in actual.iter().zip(expected){assert!((x-y).abs()<0.00001);}
}
