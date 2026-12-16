(define (problem blocks-18) (:domain blocks)
 (:objects b0 b1 b2 b3)
 (:init (handempty) (ontable b3) (clear b2) (on b0 b3) (on b1 b0) (on b2 b1))
 (:goal (and (on b3 b1))))
