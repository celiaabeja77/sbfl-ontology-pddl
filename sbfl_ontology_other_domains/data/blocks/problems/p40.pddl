(define (problem blocks-40) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b0) (clear b4) (on b2 b0) (on b5 b2) (on b3 b5) (on b1 b3) (on b4 b1))
 (:goal (and (on b5 b0) (on b4 b3) (on b2 b5))))
