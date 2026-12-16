(define (problem blocks-43) (:domain blocks)
 (:objects b0 b1 b2 b3 b4 b5)
 (:init (handempty) (ontable b3) (clear b3) (ontable b5) (clear b2) (on b2 b5) (ontable b0) (clear b0) (ontable b4) (clear b4) (ontable b1) (clear b1))
 (:goal (and (on b5 b3) (on b4 b0) (on b2 b5))))
