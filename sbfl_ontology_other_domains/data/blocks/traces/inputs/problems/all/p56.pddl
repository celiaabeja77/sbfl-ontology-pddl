(define (problem blocks-56) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5 b6)
 (:init (handempty) (ontable b0) (clear b5) (on b5 b0) (ontable b2) (clear b2) (ontable b6) (clear b1) (on b1 b6) (ontable b4) (clear b4) (ontable b3) (clear b3))
 (:goal (and (on b4 b3) (on b1 b5) (on b6 b0) (on b2 b6))))
