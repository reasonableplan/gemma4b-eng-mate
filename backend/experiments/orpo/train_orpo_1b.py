"""Local ORPO fine-tune of gemma-3-1B on a 6GB GPU (RTX 4050, via WSL2).

1B (not 4B) so QLoRA training fits in 6GB VRAM. The unsloth-hosted model is
usually ungated, avoiding the gemma HF license gate. Run inside WSL:

    cd ~/orpo && source .venv/bin/activate && python train_orpo_1b.py

Outputs english-buddy-1b-orpo.gguf for `ollama create`. The 1B is weaker than
the app's 4B — this proves the pipeline runs on your own laptop.
"""

import torch
from datasets import load_dataset
from trl import ORPOConfig, ORPOTrainer
from unsloth import FastLanguageModel

print("CUDA:", torch.cuda.is_available(), torch.cuda.get_device_name(0) if torch.cuda.is_available() else "")

MAX_SEQ = 1024

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/gemma-3-1b-it",
    max_seq_length=MAX_SEQ,
    load_in_4bit=True,
)
model = FastLanguageModel.get_peft_model(
    model,
    r=8,
    lora_alpha=16,
    lora_dropout=0.0,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth",
)

dataset = load_dataset("json", data_files="preference.jsonl", split="train")

trainer = ORPOTrainer(
    model=model,
    processing_class=tokenizer,
    args=ORPOConfig(
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        num_train_epochs=3,
        learning_rate=8e-6,
        beta=0.1,
        max_length=MAX_SEQ,
        max_prompt_length=768,
        logging_steps=1,
        optim="adamw_8bit",
        output_dir="orpo_out",
        report_to="none",
    ),
    train_dataset=dataset,
)
trainer.train()

model.save_pretrained_gguf("english-buddy-1b-orpo", tokenizer, quantization_method="q4_k_m")
print("DONE: english-buddy-1b-orpo gguf written")
