(define (problem blocks-36) (:domain blocks)
 (:objects b0 b1 b2 b3)
 (:init (handempty) (ontable b1) (clear b3) (on b3 b1) (ontable b0) (clear b0) (ontable b2) (clear b2))
 (:goal (and (on b3 b1) (on b2 b3))))
