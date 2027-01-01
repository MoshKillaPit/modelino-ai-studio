"""Isolated optional GPU load test. Short-lived workers release CUDA on exit."""
import sys
import neural
from neural import torch,root
key=sys.argv[1]
with torch.inference_mode():
 if key=='vision':
  from transformers import Qwen3VLForConditionalGeneration,AutoProcessor
  model=Qwen3VLForConditionalGeneration.from_pretrained(root/key,dtype=torch.bfloat16,device_map='cuda')
  proc=AutoProcessor.from_pretrained(root/key)
  assert torch.isfinite(model(**proc.tokenizer('Modelino',return_tensors='pt').to('cuda')).logits).all()
 elif key=='image':
  from diffusers import StableDiffusionXLPipeline
  model=StableDiffusionXLPipeline.from_pretrained(str(root/key),variant='fp16',use_safetensors=True,torch_dtype=torch.float16,local_files_only=True,add_watermarker=False).to('cuda')
  assert torch.isfinite(model.encode_prompt('sculpture')[0]).all()
 elif key in ('shape','mv'):
  from hy3dgen.shapegen import Hunyuan3DDiTFlowMatchingPipeline
  folder=root/('mv/hunyuan3d-dit-v2-mv' if key=='mv' else 'shape/hunyuan3d-dit-v2-mini')
  model=Hunyuan3DDiTFlowMatchingPipeline.from_single_file(str(folder/'model.fp16.safetensors'),str(folder/'config.yaml'),use_safetensors=True)
  param=next(model.model.parameters())
  assert param.is_cuda and torch.isfinite(param).all()
 else:raise ValueError(key)
 torch.cuda.synchronize()
 print('OK • пик выделения PyTorch %.2f ГиБ'%(torch.cuda.max_memory_allocated()/2**30),flush=True)
