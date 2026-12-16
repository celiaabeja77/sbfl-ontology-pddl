(define (problem blocks-52) (:domain blocks)
 (:objects b0 b1 b2)
 (:init (handempty) (ontable b1) (clear b0) (on b2 b1) (on b0 b2))
 (:goal (and (on b1 b2))))
