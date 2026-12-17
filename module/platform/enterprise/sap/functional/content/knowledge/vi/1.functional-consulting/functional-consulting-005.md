# Phân biệt giải pháp chuẩn, cấu hình, mở rộng và thay đổi quy trình

## Mục tiêu học tập

Khi người dùng nói “SAP chưa đáp ứng”, người tư vấn functional cần xác định khoảng thiếu nằm ở đâu: người dùng chưa biết năng lực sẵn có, hệ thống chưa được cấu hình đúng, dữ liệu chưa đầy đủ, phần mềm cần thêm năng lực hay doanh nghiệp cần đổi cách làm việc. Mỗi nguyên nhân dẫn đến một loại giải pháp và một cách kiểm chứng khác nhau.

Trong phạm vi SAP Functional, quyết định này phải xét đồng thời tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Một giải pháp làm màn hình thuận tiện hơn nhưng khiến chứng từ, tồn kho, công nợ hoặc bút toán mất nhất quán chưa phải giải pháp hoàn chỉnh.

Sau bài học, bạn có thể:

- Phân biệt giải pháp chuẩn, cấu hình, mở rộng và thay đổi quy trình bằng bản chất thay đổi.
- Nhận diện trường hợp chỉ cần xử lý dữ liệu, phân quyền hoặc hướng dẫn sử dụng.
- Phân tích một yêu cầu thành kết quả nghiệp vụ, điểm thiếu, phương án và bằng chứng lựa chọn.
- Xác định tác động liên phân hệ và tiêu chí kiểm thử cho từng phương án.

Các ví dụ là tình huống học tập, không khẳng định một tính năng cụ thể có mặt trong mọi phiên bản SAP. Trước khi chốt giải pháp, phải xác minh sản phẩm, phiên bản, hình thức triển khai, phạm vi chức năng đã kích hoạt và các điều kiện sử dụng của hệ thống đích.

## 1. Bốn khái niệm không phải bốn lựa chọn loại trừ nhau

Một quy trình thường dùng năng lực chuẩn, được điều chỉnh bằng cấu hình, đi kèm thay đổi cách làm việc và chỉ mở rộng tại một số điểm cần thiết. Do đó, không nên bắt người phân tích phải gắn toàn bộ yêu cầu vào đúng một nhãn duy nhất.

| Khái niệm | Bản chất | Câu hỏi nhận diện | Ví dụ ở mức nghiệp vụ |
|---|---|---|---|
| Giải pháp chuẩn | Sử dụng năng lực, đối tượng và luồng xử lý do SAP cung cấp trong phạm vi hệ thống đích | Năng lực có sẵn có đáp ứng kết quả yêu cầu khi dùng đúng cách không? | Dùng đơn mua, nhận hàng, kiểm tra hóa đơn và công nợ để theo dõi mua hàng |
| Cấu hình | Thiết lập các lựa chọn và quy tắc được sản phẩm hỗ trợ để vận hành năng lực chuẩn | Có thể đạt hành vi cần thiết qua cơ chế cấu hình được cung cấp không? | Thiết lập điều kiện xác định luồng phê duyệt, dung sai hoặc tài khoản theo khả năng hệ thống |
| Mở rộng | Bổ sung dữ liệu, logic, giao diện, ứng dụng hoặc khả năng tích hợp vượt phần đáp ứng của cấu hình nghiệp vụ | Cần tạo thêm năng lực hay đối tượng mở rộng nào để lấp khoảng thiếu đã chứng minh? | Thêm trường nghiệp vụ qua điểm mở rộng được hỗ trợ; xây ứng dụng bổ sung dùng API phù hợp |
| Thay đổi quy trình | Thay đổi trình tự, trách nhiệm, đầu vào, thời điểm hoặc cách kiểm soát công việc | Doanh nghiệp cần làm việc khác đi thế nào để đạt kết quả? | Bộ phận kho ghi nhận nhận hàng đúng thời điểm; kế toán dùng chứng từ nhận hàng thay cho xác nhận qua email |

**Giải pháp chuẩn có thể cần cấu hình.** “Chuẩn” không có nghĩa hệ thống đã sẵn sàng chạy ngay với dữ liệu và quy tắc của mọi doanh nghiệp.

**Mở rộng có thể dùng công cụ chuẩn của SAP.** Nếu tạo trường tùy chỉnh hoặc bổ sung logic tại một điểm mở rộng, đó vẫn là mở rộng, kể cả khi giao diện thao tác có sẵn và người thực hiện không viết nhiều mã.

**Thay đổi quy trình có thể cần hệ thống hỗ trợ.** Chuyển từ phê duyệt email sang phê duyệt trong hệ thống vừa thay đổi cách làm việc, vừa có thể cần cấu hình luồng, vai trò và thông báo.

Để tránh tranh luận thuật ngữ, tài liệu thiết kế nên ghi rõ cái gì thay đổi: tham số hoặc quy tắc cấu hình nào, đối tượng mở rộng nào, dữ liệu chủ nào và trách nhiệm vận hành nào.

## 2. Giải pháp chuẩn: bắt đầu từ kết quả, kiểm chứng bằng luồng thực tế

Giải pháp chuẩn là điểm xuất phát để đánh giá yêu cầu. Cần xem năng lực được cung cấp có thể hoàn thành công việc trong một quy trình đầu cuối hay không, thay vì so từng màn hình SAP với từng biểu mẫu cũ.

Ví dụ, người dùng muốn một bảng riêng để ghi “đã đặt”, “đã nhận”, “đã có hóa đơn” và “đã trả tiền”. Trước khi thiết kế bảng mới, functional cần thử theo dõi các trạng thái và quan hệ từ chứng từ mua, nhận hàng, hóa đơn và công nợ trong hệ thống. Có thể nhu cầu hiển thị đã được đáp ứng bằng báo cáo hoặc ứng dụng chuẩn cùng bộ lọc phù hợp.

Trong Fit-to-Standard, nhóm triển khai trình diễn quy trình chuẩn cho người am hiểu công việc thực tế, xác nhận mức phù hợp và thu thập thông tin cấu hình hoặc điều chỉnh cần thiết. Đây là cách tạo bằng chứng trước khi kết luận có khoảng thiếu. [SAP Learning — Conducting Fit-to-Standard Workshops](https://learning.sap.com/courses/exploring-core-sap-cloud-implementation-tasks/conducting-fit-to-standard-workshops_c435a654-085d-4c77-b61f-c3970f3b9453).

### Cần phân biệt năng lực sản phẩm với năng lực đang sẵn sàng sử dụng

Một chức năng được giới thiệu trong tài liệu SAP chưa đủ chứng minh nó dùng được ngay ở hệ thống hiện tại. Cần xác định:

- Đúng sản phẩm, phiên bản, hình thức triển khai và phạm vi quốc gia hoặc ngành liên quan.
- Đã có phạm vi chức năng, cấu hình nền và điều kiện kết nối cần thiết hay chưa.
- Đã có dữ liệu chủ, dữ liệu giao dịch mẫu và quyền cho vai trò thử nghiệm hay chưa.
- Chức năng có bao phủ đúng biến thể cần dùng, kể cả xử lý từng phần, đảo, trả hàng và ngoại lệ hay không.

Việc một người dùng không thấy ứng dụng có thể xuất phát từ vai trò hoặc cách điều hướng. Một quy trình không chạy được có thể do thiếu dữ liệu chủ. Không được coi mọi trở ngại ban đầu là bằng chứng cần phát triển mới.

### Tiêu chí xác nhận dùng chuẩn đáp ứng

Nên trình diễn bằng dữ kiện đại diện cho doanh nghiệp, chỉ rõ đầu vào, chứng từ hình thành, trạng thái, đầu ra và tác động kế toán. Người dùng xác nhận được công việc đã hoàn thành; nhóm functional đối chiếu được kết quả với yêu cầu.

Nếu ứng dụng chuẩn đã đáp ứng nhưng tên cột hoặc cách sắp xếp khác bảng cũ, cần làm rõ đây là khác biệt hình thức hay cản trở nghiệp vụ thực sự. Khác biệt không tự động là khoảng thiếu cần mở rộng.

## 3. Cấu hình: chọn hành vi trong phạm vi sản phẩm hỗ trợ

Cấu hình nghiệp vụ điều chỉnh cách hệ thống dùng năng lực sẵn có. Các ví dụ thường gặp gồm quy tắc tổ chức, tham số kiểm soát, điều kiện xác định, dung sai, tài khoản và luồng phê duyệt được sản phẩm hỗ trợ.

Điểm nhận diện quan trọng là **cơ chế được sử dụng**, không phải số phút cần thực hiện. Một thay đổi qua giao diện cấu hình có thể ảnh hưởng toàn bộ quy trình ghi sổ; một phần mở rộng nhỏ có thể chỉ ảnh hưởng một trường thông tin.

### 3.1. Phân biệt cấu hình với dữ liệu chủ và dữ liệu giao dịch

| Thay đổi | Cách hiểu phù hợp |
|---|---|
| Thiết lập cơ chế xác định tài khoản cho một loại nghiệp vụ theo các yếu tố hệ thống hỗ trợ | Cấu hình nghiệp vụ |
| Cập nhật dữ liệu kế toán của một đối tác hoặc thông tin định giá của một vật tư theo mô hình dữ liệu hiện có | Duy trì dữ liệu chủ |
| Chọn điều kiện thanh toán trên một hóa đơn hoặc tạo một đơn mua | Xử lý dữ liệu giao dịch |
| Điều chỉnh bộ lọc hoặc bố cục cá nhân được ứng dụng hỗ trợ | Sử dụng hoặc cá nhân hóa ứng dụng; không mặc nhiên là cấu hình nghiệp vụ dùng chung |
| Tạo trường nghiệp vụ tùy chỉnh qua công cụ extensibility | Mở rộng dữ liệu, dù thao tác trên màn hình SAP cung cấp |

Một giải pháp có thể cần cả cấu hình và dữ liệu chủ. Chẳng hạn, muốn dòng chi phí về đúng đối tượng quản trị có thể phải xử lý quy tắc xác định lẫn thông tin đầu vào. Sửa cấu hình để bù cho dữ liệu sai có thể làm các giao dịch khác bị ảnh hưởng.

### 3.2. Cấu hình cần được mô tả bằng phạm vi và kết quả

Một ghi chú như “đã cấu hình phê duyệt” là chưa đủ. Cần nêu:

1. Đối tượng và tổ chức nào áp dụng.
2. Điều kiện kích hoạt và giá trị được so sánh.
3. Hành vi tại điểm kiểm soát: cảnh báo, từ chối, yêu cầu phê duyệt hay chặn một bước tiếp theo.
4. Ai có trách nhiệm xử lý và trường hợp nào được đi tiếp.
5. Tác động với chứng từ mới, chứng từ đang xử lý và thay đổi sau phê duyệt.
6. Những quy trình hoặc nhóm dữ liệu khác có thể dùng chung thiết lập.

Không giả định cấu hình mới sẽ tự sửa chứng từ đã ghi nhận. Cần xác định hành vi thực tế và cách xử lý dữ liệu đang tồn tại theo phạm vi thay đổi.

### 3.3. Cấu hình có thể tạo tác động liên phân hệ lớn

Nếu thay đổi quy tắc xác định tài khoản của nhận hàng, cần kiểm tra cả lượng tồn, giá trị, tài khoản và chứng từ kế toán. Nếu thay đổi kiểm soát hóa đơn mua, cần xem cả khả năng ghi nhận công nợ và việc chọn khoản phải trả cho thanh toán.

Ở bán hàng, một thay đổi về điều kiện giá có thể tác động giá trị đơn, hóa đơn và doanh thu. Ở sản xuất, thay đổi liên quan ghi nhận hoặc phân bổ chi phí có thể ảnh hưởng lệnh, tồn thành phẩm và kết quả phân tích CO. Vì vậy, “không viết mã” không phải căn cứ để bỏ kiểm thử tích hợp.

## 4. Mở rộng: bổ sung năng lực, có trách nhiệm vòng đời đi kèm

Mở rộng phù hợp khi một yêu cầu cần thiết vẫn chưa được đáp ứng sau khi đã xác minh năng lực chuẩn, khả năng cấu hình và phương án thay đổi quy trình. Khoảng thiếu phải được mô tả bằng kết quả nghiệp vụ, không chỉ bằng mong muốn có một màn hình hoặc một trường mới.

Một trường mới cũng cần trả lời: ai nhập, nguồn dữ liệu là gì, có bắt buộc không, giá trị đi qua chứng từ nào, có cần xuất hiện trên hóa đơn hoặc báo cáo không và ai chịu trách nhiệm khi dữ liệu thiếu.

### 4.1. Các hình thức mở rộng ở mức khái niệm

Trong mô hình SAP S/4HANA Cloud, SAP phân biệt key user extensibility, developer extensibility và side-by-side extensibility. Các lựa chọn có thể nằm trong hệ thống hoặc ở bên ngoài; mô hình Cloud nhấn mạnh công nghệ và giao diện đã được phát hành cho mục đích mở rộng. Khả năng thực tế phải được xác minh với hệ thống đích. [SAP Learning — Introducing the SAP S/4HANA Cloud Extensibility Model](https://learning.sap.com/courses/practicing-clean-core-extensibility-for-sap-s-4hana-cloud/introducing-the-sap-s-4hana-cloud-extensibility-model_ccb4be88-d66d-47e1-96a0-3341dc007416).

| Hình thức khái quát | Ví dụ nhu cầu | Điều functional phải làm rõ |
|---|---|---|
| Mở rộng qua công cụ dành cho key user | Thêm trường hoặc điều chỉnh nội dung được phép mở rộng | Ý nghĩa trường, phạm vi sử dụng, tính bắt buộc, truyền dữ liệu và tiêu chí kiểm thử |
| Mở rộng do nhà phát triển thực hiện trong hệ thống | Bổ sung logic tại điểm mở rộng phù hợp | Thời điểm chạy, điều kiện, dữ liệu vào/ra, cách báo lỗi và ảnh hưởng tới giao dịch |
| Mở rộng side-by-side | Ứng dụng hoặc dịch vụ bổ sung tích hợp với SAP | Ranh giới trách nhiệm, nguồn dữ liệu, giao diện, thời điểm đồng bộ và xử lý lỗi |

Side-by-side thường xây phần mở rộng bên ngoài SAP S/4HANA, kết nối qua API và sự kiện phù hợp. Việc tách nơi chạy giúp quản lý vòng đời độc lập hơn nhưng vẫn cần thiết kế và kiểm chứng tích hợp. [SAP Learning — Side-by-Side Extensibility in a Nutshell](https://learning.sap.com/courses/expanding-sap-s-4hana-using-key-user-side-by-side-extensibility/side-by-side-extensibility-in-a-nutshell).

Không nên chọn kỹ thuật chỉ vì quen ABAP, quen một nền tảng bên ngoài hoặc có sẵn nhóm lập trình. Nhóm functional mô tả nhu cầu và ngữ nghĩa nghiệp vụ; kiến trúc sư và nhóm kỹ thuật cùng xác nhận cách triển khai phù hợp.

### 4.2. Tích hợp không mặc nhiên đồng nghĩa phát triển tùy chỉnh

Nếu có nội dung tích hợp được cung cấp sẵn và đáp ứng đầy đủ yêu cầu, giải pháp có thể chủ yếu là kích hoạt, cấu hình và vận hành nội dung đó. Nếu cần thêm logic, ánh xạ riêng hoặc ứng dụng mới, phải mô tả phần nào dùng sẵn và phần nào được mở rộng.

Tương tự, một điểm mở rộng được hỗ trợ khác với việc sửa trực tiếp đối tượng chuẩn của SAP. **Modification** là việc thay đổi đối tượng chuẩn; cần nhận diện riêng vì tác động hỗ trợ và nâng cấp khác với sử dụng điểm mở rộng. Không dùng từ “customize” để gộp cấu hình, mở rộng và sửa đối tượng chuẩn thành cùng một việc.

### 4.3. Không kết luận mở rộng thành công chỉ từ màn hình

Với dữ liệu bổ sung, cần theo dõi nguồn, kiểm tra hợp lệ, quyền thay đổi, lưu trữ, truyền tới bước sau và báo cáo. Với logic bổ sung, cần kiểm tra chạy đúng thời điểm, không chạy lặp gây sai và không bỏ sót trường hợp ngoại lệ.

Với tích hợp, phải có cách xử lý khi hệ thống đích không phản hồi, gửi trùng, gửi chậm hoặc một phần chuỗi đã thành công. Nếu dịch vụ bên ngoài trả về dữ liệu phê duyệt, cần xác định phản hồi đó thuộc đúng đối tượng, đúng phiên bản dữ liệu và còn hiệu lực hay không.

Mở rộng theo nguyên tắc clean core ưu tiên ranh giới và giao diện được hỗ trợ, giúp hạn chế phụ thuộc không cần thiết vào phần lõi. Điều đó không xóa nghĩa vụ kiểm thử hồi quy, giám sát, quản lý quyền và bảo trì của doanh nghiệp.

## 5. Thay đổi quy trình: thay đổi cách tổ chức thực hiện công việc

Nhiều yêu cầu phát sinh vì doanh nghiệp muốn tái tạo thói quen cũ trong hệ thống mới. Functional cần tìm mục tiêu đằng sau thói quen ấy.

Ví dụ, kế toán hỏi: “Có thể thêm nút xác nhận đã nhận hàng trên hóa đơn không?” Sau phân tích, vấn đề là kho thường nhận hàng thực tế nhưng chưa ghi nhận trên hệ thống; kế toán phải gọi điện xác minh. Nếu thêm nút chỉ sao chép một xác nhận không có bằng chứng nhận hàng, hệ thống sẽ có hai nguồn trạng thái dễ mâu thuẫn.

Một phương án thay đổi quy trình có thể là xác định người chịu trách nhiệm ghi nhận nhận hàng, thời hạn xử lý, bằng chứng cần có và cơ chế theo dõi nhận hàng chưa ghi nhận. Kế toán dùng thông tin nhận hàng hợp lệ để xử lý hóa đơn theo kiểm soát đã thống nhất. Nếu cần cảnh báo hoặc bảng theo dõi, tiếp tục xác minh công cụ chuẩn và phần cấu hình trước khi đề xuất mở rộng.

### Những yếu tố phải thiết kế khi đổi quy trình

- **Trình tự:** bước nào phải hoàn thành trước, bước nào được thực hiện song song, ngoại lệ nào được chấp nhận.
- **Trách nhiệm:** ai tạo, kiểm tra, phê duyệt, xử lý ngoại lệ và bàn giao.
- **Thời điểm:** khi nào sự kiện vật lý được ghi nhận, khi nào chứng từ được kiểm tra.
- **Bằng chứng:** thông tin nào đủ để cho phép bước tiếp theo.
- **Cách vận hành:** khối lượng công việc, người thay thế và cách xử lý tồn đọng.
- **Đo lường:** chỉ tiêu nào cho thấy cách làm mới đạt mục tiêu.

Thay đổi quy trình không phải phương án không tốn chi phí. Nó có thể cần đào tạo, điều chỉnh trách nhiệm, làm sạch dữ liệu, chuyển đổi công việc đang dở và hỗ trợ người dùng. Nếu người chịu trách nhiệm không thể thực hiện trong điều kiện thực tế, sơ đồ đẹp vẫn không tạo ra quy trình khả thi.

Cũng không nên ép thay đổi quy trình để né một yêu cầu bắt buộc đã được xác nhận. Cần làm rõ ràng buộc và đánh giá giải pháp đáp ứng được ràng buộc đó, thay vì mặc định chuẩn luôn đúng với mọi hoàn cảnh.

## 6. Trình tự đánh giá một yêu cầu

### Bước 1 — Viết lại bằng kết quả nghiệp vụ

Yêu cầu ban đầu “cần một chương trình mới để khóa đơn mua” chứa sẵn một phương án kỹ thuật. Hãy làm rõ mục tiêu: loại đơn nào phải bị ngăn ở bước nào, theo điều kiện gì và ai có quyền xử lý ngoại lệ.

Có thể dùng mẫu:

> Khi [sự kiện] xảy ra với [đối tượng và phạm vi], hệ thống hoặc vai trò [trách nhiệm] phải thực hiện [hành vi], để đạt [kết quả]. Bằng chứng hoàn thành là [đầu ra kiểm chứng được].

### Bước 2 — Kiểm tra dữ liệu, quyền và năng lực chuẩn

Tái hiện tình huống với dữ liệu phù hợp. Kiểm tra người dùng đang dùng đúng chức năng, đúng vai trò và đúng phạm vi dữ liệu chưa. Trình diễn cả luồng bình thường và ngoại lệ quan trọng.

Nếu thiếu dữ liệu chủ, sửa dữ liệu theo trách nhiệm được giao rồi thử lại. Nếu khả năng chuẩn đáp ứng, ghi lại cách sử dụng và các điều kiện cần, tránh ghi nhận thành yêu cầu phát triển mới.

### Bước 3 — Xác minh cấu hình và phương án quy trình

Xác định cơ chế cấu hình có thể đáp ứng phần nào, phạm vi ảnh hưởng và hành vi thật tại điểm kiểm soát. Đồng thời trao đổi với chủ quy trình xem có thể thay đổi trình tự, trách nhiệm hoặc đầu vào để đạt cùng mục tiêu hay không.

Không hạ tiêu chí chỉ để đánh dấu “fit”. Nếu giải pháp chỉ cảnh báo nhưng yêu cầu thực sự là ngăn xử lý, đó vẫn là một khoảng thiếu cần giải quyết.

### Bước 4 — Chứng minh phần còn thiếu trước khi mở rộng

Nêu rõ chức năng nào đã đáp ứng, cấu hình nào đã thử, thay đổi quy trình nào khả thi và kết quả nào vẫn chưa đạt. Sau đó đề xuất phần mở rộng nhỏ nhất đủ đáp ứng nhu cầu, cùng điểm tích hợp và tiêu chí vận hành.

Nếu chưa có bằng chứng về khả năng sản phẩm, kết luận phải ghi “chưa xác minh”, kèm việc cần làm tiếp. Không biến giả định thành cam kết thiết kế.

### Bước 5 — So sánh phương án theo vòng đời

| Tiêu chí | Nội dung cần xem |
|---|---|
| Mức đáp ứng | Có đáp ứng đầy đủ yêu cầu quan trọng và các ngoại lệ đã xác định không? |
| Tác động dữ liệu | Dữ liệu chủ, chứng từ, bút toán, đối tượng chi phí và báo cáo nào bị ảnh hưởng? |
| Khả năng vận hành | Ai xử lý lỗi, theo dõi trạng thái và hỗ trợ người dùng? |
| Nâng cấp và bảo trì | Phụ thuộc nào cần quản lý; phải kiểm thử lại những gì? |
| Chi phí toàn vòng đời | Phân tích, thiết lập, phát triển, đào tạo, chạy hệ thống, hỗ trợ và thay đổi sau này |
| Trải nghiệm và khối lượng | Thao tác có khả thi với tần suất và số lượng giao dịch thực tế không? |
| Rủi ro và khả năng phục hồi | Khi lỗi giữa chuỗi, có phát hiện, ngăn lặp và xử lý tiếp được không? |
| Bằng chứng | Kết luận dựa vào trình diễn, thử nghiệm hay giả định nào? |

Thứ tự đánh giá chuẩn rồi đến cấu hình, thay đổi quy trình và phần mở rộng cần thiết là cách tìm bằng chứng, không phải bảng xếp hạng chi phí cố định. Một phần mở rộng nhỏ, được hỗ trợ và có mục tiêu rõ có thể phù hợp hơn một chuỗi thao tác thủ công phức tạp.

## 7. Tình huống minh họa: kiểm soát đơn mua trước khi gửi nhà cung cấp

### 7.1. Dữ kiện và yêu cầu

Doanh nghiệp A sử dụng VND và muốn kiểm soát đơn mua hàng tồn kho trước khi phát hành cho nhà cung cấp. Đây là tình huống độc lập của bài, với các yêu cầu học tập sau:

- Luồng nghiệp vụ gồm đơn mua, nhận hàng, hóa đơn và thanh toán theo quan hệ tham chiếu.
- Mọi đơn mua có tổng giá trị thuần **từ 100.000.000 VND trở lên** phải được trưởng bộ phận phê duyệt trước khi phát hành.
- Giá trị xét ngưỡng là tổng giá trị thuần của một đơn mua, không gồm thuế; ví dụ không có ngoại tệ hoặc quy đổi.
- Nếu sau phê duyệt có thay đổi trường dữ liệu trọng yếu theo chính sách của doanh nghiệp, phải đánh giá lại điều kiện phê duyệt trước khi phát hành tiếp.
- Kho cần ghi nhận đúng sự kiện nhận hàng; kế toán cần nhìn được bằng chứng nhận hàng trong quá trình kiểm tra hóa đơn.
- Một nhóm nhà cung cấp cần có kết quả đánh giá bổ sung từ dịch vụ bên ngoài trước khi đơn mua được phê duyệt cuối cùng. Giả định phân tích đã xác nhận kết quả này chưa có trong dữ liệu và khả năng chuẩn của hệ thống đích.

Bài chỉ xác định yêu cầu. Không giả định mọi công cụ phê duyệt đều hỗ trợ sẵn toàn bộ điều kiện trên.

### 7.2. Phân rã thành các thành phần giải pháp

| Thành phần nhu cầu | Hướng xử lý cần đánh giá | Bằng chứng để chốt |
|---|---|---|
| Theo dõi từ đơn mua đến thanh toán | Dùng năng lực và chứng từ chuẩn trong phạm vi triển khai | Chạy được chuỗi, truy được chứng từ và đối chiếu được kết quả |
| Ngưỡng 100.000.000 VND và người phê duyệt | Cấu hình nếu công cụ chuẩn hỗ trợ đúng điều kiện, phạm vi và điểm chặn | Kiểm thử dưới, bằng, trên ngưỡng; đúng người; chưa duyệt không phát hành được |
| Đánh giá lại sau thay đổi trọng yếu | Xác minh hành vi chuẩn và cấu hình trước; nếu thiếu mới thiết kế bổ sung | Sửa dữ liệu sau duyệt không tạo đường đi vòng qua điều kiện cần kiểm soát |
| Kho ghi nhận đúng thời điểm, kế toán dùng bằng chứng hệ thống | Thay đổi trách nhiệm và cách bàn giao, kết hợp chức năng chuẩn | Người dùng thực hiện được; lượng, chứng từ và thời điểm phản ánh đúng sự kiện |
| Nhận kết quả đánh giá từ dịch vụ bên ngoài | Kiểm tra nội dung tích hợp sẵn; thiết kế mở rộng cho phần chưa được đáp ứng | Kết quả gắn đúng nhà cung cấp hoặc đơn mua, đúng thời hạn; có cách xử lý khi thiếu hoặc lỗi |

Giải pháp tổng thể có thể chứa cả bốn nhóm. Đặt tên dự án là “phát triển chương trình phê duyệt” sẽ che khuất phần có thể dùng chuẩn, phần cần cấu hình và phần thay đổi công việc.

### 7.3. Chi tiết phải chốt cho kết quả đánh giá bên ngoài

Functional cần xác định các yếu tố nghiệp vụ trước khi nhóm kỹ thuật chọn giao diện:

- Kết quả đánh giá thuộc nhà cung cấp hay từng đơn mua, và có hiệu lực trong khoảng thời gian nào.
- Những giá trị trạng thái nào cho phép tiếp tục; cách xử lý trạng thái chưa có kết quả hoặc hết hạn.
- Tại thời điểm nào cần kết quả; có cho lưu nháp nhưng chưa cho phê duyệt cuối cùng hay không.
- Khi một nhà cung cấp bị thay trên đơn mua, kết quả cũ còn được sử dụng hay phải đánh giá lại.
- Ai xử lý dịch vụ không phản hồi; có cơ chế ngoại lệ được doanh nghiệp quy định không.
- Bằng chứng nào giải thích được vì sao đơn đã được cho phép hoặc bị ngăn.

Nếu dùng trao đổi bất đồng bộ, cần kiểm thử kết quả đến muộn, đến trùng hoặc đến sau khi dữ liệu gốc đã đổi. Một phản hồi thành công về kỹ thuật chưa chứng minh kết quả còn đúng với trạng thái nghiệp vụ hiện tại.

### 7.4. Bộ kiểm thử tối thiểu cho quyết định thiết kế

| Tình huống | Điều cần chứng minh |
|---|---|
| Giá trị thuần 99.999.999 VND | Không kích hoạt điều kiện phê duyệt theo ngưỡng này; các điều kiện khác vẫn được xét |
| Giá trị thuần 100.000.000 VND | Kích hoạt đúng vì yêu cầu dùng “từ ngưỡng trở lên” |
| Giá trị thuần 100.000.001 VND | Kích hoạt đúng, không có khoảng hở ngay trên ngưỡng |
| Chưa có phê duyệt cần thiết | Không thể phát hành qua các đường xử lý nằm trong phạm vi thiết kế |
| Đã duyệt rồi thay đổi trường trọng yếu | Hành vi đánh giá lại đúng chính sách đã xác nhận |
| Nhà cung cấp thuộc nhóm cần đánh giá, dịch vụ không phản hồi | Trạng thái, thông báo và trách nhiệm xử lý đúng thiết kế; không mặc nhiên coi thiếu dữ liệu là đạt |
| Nhận kết quả đánh giá trùng hoặc muộn | Không áp sai đối tượng, không tạo xử lý trùng, không dùng kết quả đã mất hiệu lực |
| Đơn mua hợp lệ đi tiếp tới nhận hàng và hóa đơn | Kiểm soát không làm mất quan hệ chứng từ hoặc tạo sai lượng, giá trị và công nợ |

Đối với chuỗi mua hàng tồn kho có định giá, không có thuế hoặc chênh lệch trong ca kiểm thử, có thể đối chiếu tác động nhận hàng và hóa đơn tới tồn kho, GR/IR và phải trả theo thiết kế kế toán. Mục đích là chứng minh phần kiểm soát mới phối hợp đúng với nghiệp vụ tiếp theo, không chỉ chứng minh màn hình phê duyệt hoạt động.

## 8. Ghi lại quyết định để người khác có thể kiểm tra

Một quyết định giải pháp nên đủ rõ để người không tham gia trao đổi vẫn hiểu nhu cầu và đánh giá phương án. Có thể dùng khung sau:

```text
Mã yêu cầu:
Quy trình và bước chịu ảnh hưởng:
Kết quả nghiệp vụ cần đạt:
Phạm vi và dữ kiện:
Khả năng chuẩn đã xác minh:
Cấu hình đã đánh giá:
Thay đổi quy trình có thể thực hiện:
Khoảng thiếu còn lại:
Phương án lựa chọn và lý do:
Đối tượng mở rộng hoặc tích hợp, nếu có:
Tác động dữ liệu chủ, chứng từ, bút toán và báo cáo:
Tiêu chí nghiệm thu và các ngoại lệ:
Trách nhiệm vận hành, bảo trì:
Giả định hoặc điểm chưa xác minh:
```

Không chỉ ghi “chuẩn không đáp ứng”. Hãy nêu dữ kiện khiến chuẩn chưa đáp ứng, hành vi đã quan sát và khoảng thiếu còn lại. Tương tự, không chỉ ghi “dùng cấu hình”: cần chỉ rõ cơ chế, phạm vi và bằng chứng kiểm thử.

Trước khi chuyển thay đổi sang môi trường sử dụng, cần thống nhất các thành phần phụ thuộc: cấu hình, đối tượng mở rộng, dữ liệu chủ, quyền, kết nối và hướng dẫn vận hành. Thứ tự chuyển và điều kiện kích hoạt phải phù hợp với kiến trúc thực tế. Thay đổi quy trình cũng cần có người nhận trách nhiệm và sẵn sàng thực hiện.

## 9. Những sai lầm thường gặp

### Gắn “chuẩn” với “không phải làm gì”

Năng lực có sẵn vẫn cần dữ liệu, cấu hình, quyền và quy trình phù hợp. Nếu bỏ các điều kiện này, một màn trình diễn có thể chạy được nhưng người dùng thực tế không thể vận hành.

### Gắn “không viết mã” với “chỉ là cấu hình”

Trường tùy chỉnh, đối tượng mở rộng hoặc logic tạo qua công cụ trực quan vẫn có dữ liệu và vòng đời cần quản lý. Hãy phân loại theo kết quả tạo ra và cơ chế sử dụng.

### Tạo trường mới trước khi xác minh trường có sẵn

Hai trường cùng lưu một ý nghĩa có thể dẫn đến nhập khác nhau, báo cáo mâu thuẫn và tích hợp không biết dùng nguồn nào. Phải xác định ngữ nghĩa và nguồn dữ liệu có thẩm quyền trước.

### Đổi quy trình bằng cách thêm việc thủ công nhưng không chỉ định người làm

Nếu giải pháp yêu cầu ai đó kiểm tra một bảng mỗi ngày, phải xác định người phụ trách, khối lượng, hạn xử lý và bằng chứng hoàn thành. Việc thủ công chưa được tổ chức không phải biện pháp kiểm soát đã vận hành.

### Chọn mở rộng chỉ để mô phỏng giao diện cũ

Cần chứng minh lợi ích nghiệp vụ hoặc khả năng sử dụng mà giải pháp mới đem lại. Sự quen thuộc là một yếu tố, nhưng phải được cân cùng chi phí và trách nhiệm bảo trì.

### Bỏ qua chứng từ và bút toán sau bước được sửa

Một tùy chỉnh ở bước mua hoặc giao hàng có thể ảnh hưởng bước hóa đơn, công nợ và báo cáo. Đối chiếu đầu cuối là một phần của việc chứng minh giải pháp, kể cả khi thay đổi ban đầu chỉ nằm ở một phân hệ.

## 10. Bài tập tự đối chiếu

### Đề bài

Một nhóm người dùng nêu năm nhu cầu độc lập:

1. Muốn báo cáo các đơn mua chưa nhận đủ, trong khi hệ thống đích đã có báo cáo chuẩn đáp ứng và người dùng có thể được cấp đúng vai trò, hướng dẫn bộ lọc.
2. Muốn áp ngưỡng phê duyệt riêng cho một nhóm đơn mua; giả định đã xác minh công cụ chuẩn hỗ trợ đúng điều kiện và điểm kiểm soát cần thiết.
3. Muốn thêm mã phân loại nội bộ chưa có trong mô hình dữ liệu đáp ứng nhu cầu; mã cần được truyền tới bước sau qua cơ chế mở rộng được hỗ trợ.
4. Kho nhận hàng thực tế nhưng ghi sổ chậm, khiến kế toán phải gọi điện kiểm tra trước khi xử lý hóa đơn.
5. Một vật tư thiếu thông tin dữ liệu chủ cần thiết nên chức năng chuẩn báo lỗi; không có khoảng thiếu chức năng.

Với mỗi nhu cầu, hãy xác định hướng xử lý chính, công việc hỗ trợ và bằng chứng hoàn thành. Đồng thời trả lời: việc một trường tùy chỉnh được tạo bằng ứng dụng SAP có làm nó trở thành cấu hình nghiệp vụ thông thường hay không?

### Tự đối chiếu

| Nhu cầu | Hướng xử lý chính | Bằng chứng hoàn thành |
|---|---|---|
| 1 | Sử dụng giải pháp chuẩn, xử lý vai trò và hướng dẫn người dùng | Người dùng truy cập được báo cáo, lọc đúng phạm vi và đối chiếu được lượng còn nhận |
| 2 | Cấu hình cơ chế chuẩn đã xác minh; có thể kèm thay đổi trách nhiệm phê duyệt | Các giá trị dưới, tại, trên ngưỡng và các trạng thái xử lý cho kết quả đúng |
| 3 | Mở rộng dữ liệu và luồng truyền thông tin trong phạm vi hỗ trợ | Mã được kiểm tra, lưu, truyền, hiển thị hoặc báo cáo đúng yêu cầu; xét cả thiếu và sai giá trị |
| 4 | Thay đổi quy trình về thời điểm, trách nhiệm và bằng chứng nhận hàng; kết hợp công cụ chuẩn hoặc theo dõi phù hợp | Sự kiện vật lý được ghi nhận đúng, tồn và chứng từ khớp, kế toán sử dụng được thông tin đáng tin cậy |
| 5 | Hoàn thiện dữ liệu chủ theo quy tắc hiện có | Dữ liệu đúng trong phạm vi tổ chức cần dùng; chức năng chạy được và kết quả liên quan đúng |

Trường tùy chỉnh vẫn là mở rộng dù được tạo bằng công cụ SAP. Hãy xem doanh nghiệp đã bổ sung đối tượng hoặc ngữ nghĩa dữ liệu nào và phải quản lý những phụ thuộc nào, thay vì chỉ xem giao diện thao tác có viết mã hay không.

Khi chọn giải pháp SAP Functional, điều quyết định là kết quả nghiệp vụ được chứng minh cùng trách nhiệm vận hành rõ ràng. Phân biệt đúng chuẩn, cấu hình, mở rộng và thay đổi quy trình giúp nhóm triển khai đặt công việc vào đúng chỗ và kiểm chứng đầy đủ tác động từ dữ liệu chủ đến chứng từ, bút toán và báo cáo.