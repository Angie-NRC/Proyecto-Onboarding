import React, { useState } from 'react';
import { ActiveScreen } from '../../types';

interface UploadResourceViewProps {
  onNavigate: (screen: ActiveScreen) => void;
  onPublishResource: (title: string) => void;
  onSaveDraft: () => void;
}

export const UploadResourceView: React.FC<UploadResourceViewProps> = ({
  onNavigate,
  onPublishResource,
  onSaveDraft,
}) => {
  const [title, setTitle] = useState('');
  const [category, setCategory] = useState('');
  const [duration, setDuration] = useState('45');
  const [description, setDescription] = useState('');
  const [uploadedFiles, setUploadedFiles] = useState<string[]>([]);
  const [questions, setQuestions] = useState([
    {
      id: 1,
      text: 'What is the primary protocol for emergency field evacuations in zone C?',
      options: ['Option A: Wait for road patrol confirmation', 'Correct Option: Immediate radio rally to Point Alpha'],
      correctIndex: 1,
    },
  ]);

  const handleFileDrop = (e: React.DragEvent) => {
    e.preventDefault();
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      const names = Array.from(e.dataTransfer.files).map((f) => f.name);
      setUploadedFiles((prev) => [...prev, ...names]);
    }
  };

  const handleFileSelect = (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      const names = Array.from(e.target.files).map((f) => f.name);
      setUploadedFiles((prev) => [...prev, ...names]);
    }
  };

  const handleAddQuestion = () => {
    setQuestions((prev) => [
      ...prev,
      {
        id: Date.now(),
        text: '',
        options: ['Opción A', 'Opción B (Correcta)'],
        correctIndex: 1,
      },
    ]);
  };

  const handleDeleteQuestion = (qId: number) => {
    setQuestions((prev) => prev.filter((q) => q.id !== qId));
  };

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const finalTitle = title.trim() || 'Guía Operativa de Terreno';
    onPublishResource(finalTitle);
    onNavigate('catalog');
  };

  return (
    <div className="max-w-4xl mx-auto w-full flex flex-col gap-6 pb-16">
      <div className="flex justify-between items-end border-b border-surface-variant pb-6">
        <div>
          <h2 className="font-headline font-bold text-2xl md:text-3xl text-on-surface tracking-tight mb-1">
            Upload New Resource
          </h2>
          <p className="text-sm text-on-surface-variant">
            Add new training materials, videos, or field documentation to the NRC portal.
          </p>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="space-y-6">
        {/* Resource Details Card */}
        <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant p-6 md:p-8 shadow-xs">
          <h3 className="font-headline font-bold text-lg text-on-surface mb-6 pb-2 border-b border-surface-variant">
            Resource Details
          </h3>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="col-span-1 md:col-span-2">
              <label className="block text-xs font-bold text-on-surface-variant mb-1" htmlFor="res-title">
                Title
              </label>
              <input
                id="res-title"
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g., Field Safety Guidelines Q3"
                className="w-full border border-surface-variant rounded-lg p-2.5 text-xs font-medium focus:border-primary-container focus:ring-1 focus:ring-primary-container outline-none transition-colors"
              />
            </div>

            <div className="col-span-1">
              <label className="block text-xs font-bold text-on-surface-variant mb-1" htmlFor="res-cat">
                Category
              </label>
              <select
                id="res-cat"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="w-full border border-surface-variant rounded-lg p-2.5 text-xs font-medium bg-white focus:border-primary-container focus:ring-1 focus:ring-primary-container outline-none cursor-pointer"
              >
                <option value="">Select a category...</option>
                <option value="Security & Safety">Security & Safety</option>
                <option value="Logistics">Logistics</option>
                <option value="Humanitarian Principles">Humanitarian Principles</option>
                <option value="Management">Management</option>
              </select>
            </div>

            <div className="col-span-1">
              <label className="block text-xs font-bold text-on-surface-variant mb-1" htmlFor="res-dur">
                Estimated Duration (mins)
              </label>
              <input
                id="res-dur"
                type="number"
                value={duration}
                onChange={(e) => setDuration(e.target.value)}
                placeholder="45"
                className="w-full border border-surface-variant rounded-lg p-2.5 text-xs font-medium focus:border-primary-container focus:ring-1 focus:ring-primary-container outline-none"
              />
            </div>

            <div className="col-span-1 md:col-span-2">
              <label className="block text-xs font-bold text-on-surface-variant mb-1" htmlFor="res-desc">
                Description
              </label>
              <textarea
                id="res-desc"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                placeholder="Provide a comprehensive summary of the module content..."
                rows={4}
                className="w-full border border-surface-variant rounded-lg p-2.5 text-xs font-medium focus:border-primary-container focus:ring-1 focus:ring-primary-container outline-none resize-none"
              />
            </div>
          </div>
        </div>

        {/* Media & Files Card */}
        <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant p-6 md:p-8 shadow-xs">
          <h3 className="font-headline font-bold text-lg text-on-surface mb-6 pb-2 border-b border-surface-variant">
            Media & Files
          </h3>

          <div
            onDragOver={(e) => e.preventDefault()}
            onDrop={handleFileDrop}
            className="border-2 border-dashed border-surface-variant hover:border-primary-container rounded-2xl p-8 flex flex-col items-center justify-center text-center cursor-pointer hover:bg-surface-bright transition-all group"
          >
            <input
              type="file"
              id="fileInput"
              multiple
              onChange={handleFileSelect}
              className="hidden"
            />
            <label htmlFor="fileInput" className="cursor-pointer flex flex-col items-center">
              <span className="material-symbols-outlined text-4xl text-on-surface-variant group-hover:text-primary-container mb-2 transition-colors">
                cloud_upload
              </span>
              <p className="text-sm font-semibold text-on-surface mb-1">
                Drag and drop files here, or <span className="text-primary-container underline">browse</span>
              </p>
              <p className="text-xs text-on-surface-variant">
                Supports PDF, MP4, SCORM packages (Max 500MB)
              </p>
            </label>
          </div>

          {/* Uploaded files preview */}
          {uploadedFiles.length > 0 && (
            <div className="mt-4 flex flex-col gap-2">
              <span className="text-xs font-bold text-on-surface">Archivos seleccionados:</span>
              <div className="flex flex-wrap gap-2">
                {uploadedFiles.map((fn, idx) => (
                  <span
                    key={idx}
                    className="inline-flex items-center gap-1.5 px-3 py-1 bg-surface-container rounded-lg text-xs font-medium text-on-surface"
                  >
                    <span className="material-symbols-outlined text-[16px] text-primary">
                      attach_file
                    </span>
                    {fn}
                  </span>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Knowledge Check Section */}
        <div className="bg-surface-container-lowest rounded-2xl border border-surface-variant p-6 md:p-8 shadow-xs">
          <div className="flex justify-between items-center mb-6 pb-2 border-b border-surface-variant">
            <h3 className="font-headline font-bold text-lg text-on-surface">
              Knowledge Check
            </h3>
            <button
              type="button"
              onClick={handleAddQuestion}
              className="flex items-center text-primary-container text-xs font-bold hover:text-primary transition-colors cursor-pointer"
            >
              <span className="material-symbols-outlined mr-1 text-sm">add</span> Add Question
            </button>
          </div>

          <div className="space-y-4">
            {questions.map((q, idx) => (
              <div
                key={q.id}
                className="border border-surface-variant rounded-xl p-4 bg-surface-bright relative"
              >
                <button
                  type="button"
                  onClick={() => handleDeleteQuestion(q.id)}
                  className="absolute top-3 right-3 text-on-surface-variant hover:text-error transition-colors"
                >
                  <span className="material-symbols-outlined text-[18px]">delete</span>
                </button>

                <div className="mb-3 pr-8">
                  <label className="block text-xs font-bold text-on-surface-variant mb-1">
                    Question {idx + 1}
                  </label>
                  <input
                    type="text"
                    value={q.text}
                    onChange={(e) => {
                      const newText = e.target.value;
                      setQuestions((prev) =>
                        prev.map((item) => (item.id === q.id ? { ...item, text: newText } : item))
                      );
                    }}
                    placeholder="What is the primary protocol for..."
                    className="w-full border border-surface-variant rounded-lg p-2 text-xs font-medium bg-white focus:border-primary-container outline-none"
                  />
                </div>

                <div className="space-y-2 ml-4">
                  {q.options.map((opt, oIdx) => (
                    <div key={oIdx} className="flex items-center gap-2">
                      <input
                        type="radio"
                        checked={q.correctIndex === oIdx}
                        onChange={() => {
                          setQuestions((prev) =>
                            prev.map((item) =>
                              item.id === q.id ? { ...item, correctIndex: oIdx } : item
                            )
                          );
                        }}
                        className="text-primary-container focus:ring-primary-container accent-primary-container"
                      />
                      <input
                        type="text"
                        defaultValue={opt}
                        className={`flex-1 border rounded-lg px-3 py-1.5 text-xs font-medium ${
                          q.correctIndex === oIdx
                            ? 'border-primary-container bg-orange-50/60 font-semibold'
                            : 'border-surface-variant bg-white'
                        }`}
                      />
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>

        {/* Actions */}
        <div className="flex justify-end gap-3 pt-2">
          <button
            type="button"
            onClick={onSaveDraft}
            className="px-5 py-2.5 border border-outline/50 rounded-xl text-on-surface text-xs font-semibold hover:bg-surface-variant transition-colors cursor-pointer"
          >
            Save as Draft
          </button>
          <button
            type="submit"
            className="px-6 py-2.5 bg-primary-container text-on-primary rounded-xl text-xs font-bold hover:bg-primary transition-colors shadow-sm cursor-pointer active:scale-95 duration-150"
          >
            Publish Content
          </button>
        </div>
      </form>
    </div>
  );
};
