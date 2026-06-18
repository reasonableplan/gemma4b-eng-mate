"""ORPO fine-tune of gemma-3-4b-it for the grammar-judgment task.

RUN THIS ON A 16GB+ GPU (free Colab T4). A 6GB laptop GPU can run inference but
NOT 4B QLoRA training. After training, export GGUF and run it locally with Ollama.

This is a starting template — Unsloth/TRL APIs move fast, so pin versions and
adjust if an import breaks. Steps are ordered as Colab cells.
"""

# --- Cell 1: install (Colab) -------------------------------------------------
# !pip install -q unsloth trl peft datasets

# --- Cell 2: load 4-bit gemma + attach LoRA ----------------------------------
from datasets import load_dataset
from trl import ORPOConfig, ORPOTrainer
from unsloth import FastLanguageModel

MAX_SEQ = 2048

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/gemma-3-4b-it",  # instruction-tuned base
    max_seq_length=MAX_SEQ,
    load_in_4bit=True,
)
model = FastLanguageModel.get_peft_model(
    model,
    r=16,
    lora_alpha=16,
    lora_dropout=0.0,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
    use_gradient_checkpointing="unsloth",
)

# --- Cell 3: dataset ---------------------------------------------------------
# Upload preference.jsonl (from build_dataset.py) to the Colab working dir.
# TRL's ORPOTrainer accepts the conversational format (prompt/chosen/rejected as
# message lists) and applies the chat template itself.
dataset = load_dataset("json", data_files="preference.jsonl", split="train")

# --- Cell 4: train -----------------------------------------------------------
trainer = ORPOTrainer(
    model=model,
    processing_class=tokenizer,
    args=ORPOConfig(
        per_device_train_batch_size=1,
        gradient_accumulation_steps=4,
        num_train_epochs=3,          # small dataset -> a few epochs; watch for overfit
        learning_rate=8e-6,
        beta=0.1,                    # ORPO odds-ratio weight
        max_length=MAX_SEQ,
        max_prompt_length=1024,
        logging_steps=1,
        optim="adamw_8bit",
        output_dir="orpo_out",
        report_to="none",
    ),
    train_dataset=dataset,
)
trainer.train()

# --- Cell 5: export GGUF for Ollama ------------------------------------------
# q4_k_m keeps it small enough for a 6GB GPU at inference time.
model.save_pretrained_gguf("english-buddy-orpo", tokenizer, quantization_method="q4_k_m")
# Then, locally:
#   ollama create english-buddy -f Modelfile      (Modelfile: FROM ./english-buddy-orpo.gguf)
#   set CHAT_MODEL=english-buddy in backend/.env
