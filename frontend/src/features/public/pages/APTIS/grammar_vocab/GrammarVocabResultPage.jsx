import React from 'react';
import { Spin, Result, Button, Layout } from 'antd';
import {
  BookOutlined,
  CheckCircleFilled,
  InfoCircleOutlined,
  UnorderedListOutlined,
} from '@ant-design/icons';

import { useGrammarVocabResult } from '../../../hooks/APTIS/grammar_vocab/useGrammarVocabResult';
import ResultHeader from '../../../components/APTIS/result/ResultHeader';
import ScoreHeroCard from '../../../components/APTIS/result/ScoreHeroCard';
import ProgressSummaryBar from '../../../components/APTIS/result/ProgressSummaryBar';
import PartTabBar from '../../../components/APTIS/result/PartTabBar';
import QuestionReviewCard from '../../../components/APTIS/result/QuestionReviewCard';

const { Content } = Layout;

const getQuestionStatus = (question, userAnswers, answerDetails) => {
  const answer = userAnswers[question.id];
  const detail = answerDetails[question.id];

  if (detail?.is_correct) {
    return {
      label: 'Correct',
      className: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    };
  }

  if (!answer || String(answer).trim() === '') {
    return {
      label: 'Skipped',
      className: 'bg-slate-100 text-slate-600 border-slate-200',
    };
  }

  return {
    label: 'Incorrect',
    className: 'bg-red-50 text-red-700 border-red-200',
  };
};

const getReviewId = (tab, questionId) => `grammar-vocab-review-${tab}-${questionId}`;

const formatGroupTitle = (partType, index) => {
  if (!partType) return `Question group ${index + 1}`;
  if (partType === 'GRAMMAR') return 'Grammar';

  return partType
    .replace(/^VOCAB_/, '')
    .split('_')
    .map((word) => word.charAt(0) + word.slice(1).toLowerCase())
    .join(' ');
};

const GrammarVocabResultPage = () => {
  const {
    loading,
    submission,
    testDetail,
    activeTab,
    setActiveTab,
    computedData,
    handleGoBack,
  } = useGrammarVocabResult();

  if (loading || !computedData) return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50">
      <div className="text-center">
        <Spin size="large" />
        <div className="mt-3 text-slate-400 text-sm">Loading results...</div>
      </div>
    </div>
  );

  if (!submission) return (
    <div className="min-h-screen flex items-center justify-center bg-slate-50">
      <Result
        status="404"
        title="Result not found"
        subTitle="This submission has not been submitted or does not exist."
        extra={<Button type="primary" onClick={handleGoBack} className="bg-emerald-600 border-none">Back to list</Button>}
      />
    </div>
  );

  const {
    userAnswers,
    answerDetails,
    totalQuestions,
    scoreVal,
    correctCount,
    submitDate,
    activeGroups,
    tabsConfig,
  } = computedData;

  let activeCorrect = 0;
  let activeIncorrect = 0;
  let activeSkipped = 0;

  activeGroups.forEach((group) => {
    group.questions?.forEach((question) => {
      const detail = answerDetails[question.id];
      const answer = userAnswers[question.id];
      if (detail?.is_correct) activeCorrect++;
      else if (!answer || String(answer).trim() === '') activeSkipped++;
      else activeIncorrect++;
    });
  });

  const activeQuestionCount = activeGroups.reduce(
    (count, group) => count + (group.questions?.length || 0),
    0,
  );

  const jumpToReview = (questionId) => {
    document.getElementById(getReviewId(activeTab, questionId))?.scrollIntoView({
      behavior: 'smooth',
      block: 'center',
    });
  };

  return (
    <Layout className="min-h-screen bg-gradient-to-br from-emerald-50/50 via-white to-emerald-100/30 font-sans">
      <ResultHeader
        onGoBack={handleGoBack}
        skillName="GRAMMAR & VOCAB"
        skillIcon={<BookOutlined />}
        skillColor="emerald"
        testTitle={testDetail?.title}
      />

      <Content className="px-4 md:px-6 pb-8 max-w-7xl mx-auto w-full">
        <ScoreHeroCard
          score={scoreVal}
          maxScore={50}
          correctCount={correctCount}
          totalQuestions={totalQuestions}
          submitDate={submitDate}
          skillColor="emerald"
        />

        <PartTabBar
          tabs={tabsConfig}
          activeId={activeTab}
          onChange={setActiveTab}
          skillColor="emerald"
        />

        <div className="grid items-start gap-5 lg:grid-cols-[minmax(0,0.85fr)_minmax(0,1.15fr)] lg:gap-6">
          <section
            aria-labelledby="grammar-vocab-question-list-heading"
            className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:p-6 lg:sticky lg:top-6 lg:max-h-[calc(100vh-3rem)] lg:overflow-y-auto"
          >
            <div className="mb-4 flex items-center gap-2 border-b border-slate-100 pb-3">
              <UnorderedListOutlined className="text-emerald-600 text-lg" />
              <div>
                <h2 id="grammar-vocab-question-list-heading" className="m-0 text-base font-semibold text-slate-800">
                  Question list
                </h2>
                <p className="m-0 mt-0.5 text-xs text-slate-500">
                  {activeTab === 'GRAMMAR' ? 'Grammar' : 'Vocabulary'} · {activeQuestionCount} questions
                </p>
              </div>
            </div>

            {activeGroups.length === 0 ? (
              <div className="rounded-xl bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">
                No questions available for this part.
              </div>
            ) : (
              <div className="space-y-5">
                {activeGroups.map((group, groupIndex) => (
                  <div key={group.id}>
                    <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-slate-500">
                      {formatGroupTitle(group.part_type, groupIndex)}
                    </h3>
                    <div className="space-y-2">
                      {group.questions?.map((question, questionIndex) => {
                        const questionNumber = question.question_number ?? questionIndex + 1;
                        const status = getQuestionStatus(question, userAnswers, answerDetails);
                        const reviewId = getReviewId(activeTab, question.id);

                        return (
                          <button
                            key={question.id}
                            type="button"
                            aria-label={`Go to question ${questionNumber}, ${status.label}`}
                            aria-controls={reviewId}
                            onClick={() => jumpToReview(question.id)}
                            className="min-h-11 w-full rounded-xl border border-slate-200 bg-white p-3 text-left transition-colors hover:border-emerald-300 hover:bg-emerald-50/40 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-500 focus-visible:ring-offset-2"
                          >
                            <span className="flex items-center justify-between gap-3">
                              <span className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                                <span className="flex h-7 min-w-7 items-center justify-center rounded-lg bg-slate-100 px-1.5 text-xs font-bold text-slate-700">
                                  {questionNumber}
                                </span>
                                Question {questionNumber}
                              </span>
                              <span className={`shrink-0 rounded-full border px-2 py-0.5 text-[11px] font-semibold ${status.className}`}>
                                {status.label}
                              </span>
                            </span>
                            <span className="mt-2 block whitespace-pre-wrap break-words text-sm leading-relaxed text-slate-600">
                              {question.question_text || 'Question text unavailable'}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section
            aria-labelledby="grammar-vocab-answer-review-heading"
            className="min-w-0 rounded-2xl border border-slate-200 bg-white p-5 shadow-sm md:p-6"
          >
            <div className="mb-5 flex items-center gap-2 border-b border-slate-100 pb-3">
              <CheckCircleFilled className="text-emerald-600 text-lg" />
              <div>
                <h2 id="grammar-vocab-answer-review-heading" className="m-0 text-base font-semibold text-slate-800">
                  Answer review
                </h2>
                <p className="m-0 mt-0.5 text-xs text-slate-500">
                  Check the selected answer and correct answer for each question.
                </p>
              </div>
            </div>

            <ProgressSummaryBar
              correct={activeCorrect}
              incorrect={activeIncorrect}
              skipped={activeSkipped}
              skillColor="emerald"
            />

            {activeGroups.length === 0 ? (
              <div className="py-10 text-center text-sm text-slate-500">
                No data available for this part.
              </div>
            ) : (
              activeGroups.map((group, groupIndex) => (
                <div key={group.id} className={groupIndex !== activeGroups.length - 1 ? 'mb-8 border-b border-slate-100 pb-6' : ''}>
                  {group.instruction && (
                    <div className="mb-4 flex items-start gap-2 rounded-lg border border-indigo-100 bg-indigo-50/50 p-3 text-sm text-indigo-800">
                      <InfoCircleOutlined className="mt-0.5 shrink-0 text-indigo-600" />
                      <span className="whitespace-pre-wrap font-medium leading-relaxed">{group.instruction}</span>
                    </div>
                  )}

                  {group.questions?.map((question, questionIndex) => {
                    const questionNumber = question.question_number ?? questionIndex + 1;
                    return (
                      <div key={question.id} id={getReviewId(activeTab, question.id)} className="scroll-mt-6">
                        <QuestionReviewCard
                          q={question}
                          questionNumber={questionNumber}
                          userAnswerKey={userAnswers[question.id]}
                          answerDetail={answerDetails[question.id] || {}}
                          showExplanationDefault={true}
                        />
                      </div>
                    );
                  })}
                </div>
              ))
            )}
          </section>
        </div>
      </Content>
    </Layout>
  );
};

export default GrammarVocabResultPage;
