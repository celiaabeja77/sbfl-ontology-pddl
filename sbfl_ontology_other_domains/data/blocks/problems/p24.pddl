(define (problem blocks-24) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b2) (clear b4) (on b1 b2) (on b3 b1) (on b4 b3) (ontable b0) (clear b5) (on b5 b0))
 (:goal (and (on b2 b5) (on b5 b1))))
