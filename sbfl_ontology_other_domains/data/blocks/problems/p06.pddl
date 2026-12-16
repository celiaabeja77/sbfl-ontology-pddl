(define (problem blocks-6) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b4) (clear b5) (on b6 b4) (on b2 b6) (on b1 b2) (on b3 b1) (on b5 b3) (ontable b0) (clear b0))
 (:goal (and (on b5 b0) (on b0 b6))))
