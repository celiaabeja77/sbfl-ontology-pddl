(define (problem blocks-3) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b0) (clear b2) (on b5 b0) (on b2 b5) (ontable b4) (clear b1) (on b3 b4) (on b1 b3))
 (:goal (and (on b4 b2) (on b2 b1))))
