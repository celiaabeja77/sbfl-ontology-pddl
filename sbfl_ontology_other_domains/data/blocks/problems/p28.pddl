(define (problem blocks-28) (:domain blocks)
 (:objects b0 b1 b2)
 (:init (handempty) (ontable b0) (clear b2) (on b1 b0) (on b2 b1))
 (:goal (and (on b0 b2) (on b2 b1))))
