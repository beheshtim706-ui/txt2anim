from fastapi import FastAPI
from pydantic import BaseModel
import os, uuid, time, subprocess, requests, json

app = FastAPI()
VIDEO_OUTPUT_DIR = os.environ.get('VIDEO_OUTPUT_DIR','./outputs')
os.makedirs(VIDEO_OUTPUT_DIR, exist_ok=True)

class StoryRequest(BaseModel):
    story: str
    style: str = 'cartoon'
    per_scene_duration: int = 5

# NOTE: This example uses OpenAI to split scenes and a generic HTTP provider for text->video.
# You MUST set environment variables OPENAI_API_KEY and RUNWAY_API_KEY (or switch provider).
# Also ensure ffmpeg is available in the container (Dockerfile installs it).

# ========== split story into scenes (uses OpenAI) ==========
try:
    import openai
    openai.api_key = os.environ.get('OPENAI_API_KEY', '')
except Exception:
    openai = None

def split_story_into_scenes(story_text):
    # Safe fallback: if OpenAI key not set, do a very simple split by sentences (max 5 scenes)
    if not openai or not openai.api_key:
        sentences = [s.strip() for s in story_text.replace('\n',' ').split('.') if s.strip()]
        scenes = []
        for i, s in enumerate(sentences[:5], start=1):
            scenes.append({"scene_index": i, "prompt": f"{s} (cartoon style, 2D cel-shaded)"} )
        return scenes

    system = ("You are a helpful assistant that extracts short scene descriptions from a story. "
              "Return a JSON array of objects with fields: scene_index (int), prompt (short visual prompt for an AI text-to-video model). "
              "Keep prompts concise and cartoon style. Max 8 scenes.")
    prompt = f"Split the following story into short visual scenes (max 8). Story:\n\n{story_text}\n\nOutput only valid JSON array."
    resp = openai.ChatCompletion.create(
        model='gpt-4o-mini',
        messages=[{'role':'system','content':system},{'role':'user','content':prompt}],
        temperature=0.6,
        max_tokens=500
    )
    text = resp['choices'][0]['message']['content']
    scenes = json.loads(text)
    return scenes

# ========== generate scene via provider (Runway-style example) ==========
RUNWAY_KEY = os.environ.get('RUNWAY_API_KEY','')
RUNWAY_API = os.environ.get('RUNWAY_API','https://api.runwayml.com/v1/generate/text_to_video')

def generate_scene_with_runway(prompt, duration_seconds, outpath, style='cartoon'):
    if not RUNWAY_KEY:
        # Mock: create small empty file so flow works locally for testing
        with open(outpath, 'wb') as f:
            f.write(b'') 
        return True

    headers = {'Authorization': f'Bearer {RUNWAY_KEY}', 'Content-Type':'application/json'}
    body = {
        'prompt': prompt,
        'duration': duration_seconds,
        'style': style
    }
    r = requests.post(RUNWAY_API, json=body, headers=headers, timeout=60)
    if r.status_code not in (200,201):
        raise Exception(f'Runway API error: {r.status_code} {r.text}')
    job = r.json()
    task_id = job.get('id') or job.get('taskId')
    if not task_id:
        raise Exception('No task id returned from provider')
    status_url = f"https://api.runwayml.com/v1/tasks/{task_id}"
    for _ in range(120):
        s = requests.get(status_url, headers=headers).json()
        if s.get('status') == 'succeeded':
            media = s.get('result',{}).get('media') or []
            if not media:
                raise Exception('No media in result')
            media_url = media[0]['url']
            dl = requests.get(media_url, timeout=60)
            with open(outpath, 'wb') as f:
                f.write(dl.content)
            return True
        elif s.get('status') in ('failed','cancelled'):
            raise Exception('Runway task failed: ' + str(s))
        time.sleep(2)
    raise Exception('Timeout waiting for runway task')

# ========== concat with ffmpeg ==========
def concat_videos_ffmpeg(clip_paths, outpath):
    listfile = os.path.join(VIDEO_OUTPUT_DIR, f"list_{uuid.uuid4().hex}.txt")
    with open(listfile,'w') as f:
        for p in clip_paths:
            f.write(f"file '{os.path.abspath(p)}'\n")
    cmd = ['ffmpeg','-y','-f','concat','-safe','0','-i',listfile,'-c','copy',outpath]
    subprocess.check_call(cmd)
    os.remove(listfile)
    return outpath

@app.post('/api/generate_story')
async def generate_story(req: StoryRequest):
    job_uuid = uuid.uuid4().hex
    try:
        scenes = split_story_into_scenes(req.story)
    except Exception as e:
        return {'status':'error','message':'failed to split story: '+str(e)}

    clip_paths = []
    for sc in scenes:
        idx = sc.get('scene_index')
        prompt = sc.get('prompt')
        filename = f"{job_uuid}_scene{idx}.mp4"
        outpath = os.path.join(VIDEO_OUTPUT_DIR, filename)
        try:
            generate_scene_with_runway(prompt, req.per_scene_duration, outpath, style=req.style)
            clip_paths.append(outpath)
        except Exception as e:
            return {'status':'error','message':f'failed generating scene {idx}: '+str(e)}

    final_file = os.path.join(VIDEO_OUTPUT_DIR, f"{job_uuid}_final.mp4")
    try:
        concat_videos_ffmpeg(clip_paths, final_file)
    except Exception as e:
        return {'status':'error','message':'failed concat: '+str(e)}

    return {'status':'ok','video_url': f"/outputs/{os.path.basename(final_file)}"}
