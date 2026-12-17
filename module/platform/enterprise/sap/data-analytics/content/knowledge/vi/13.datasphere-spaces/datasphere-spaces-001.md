# Xác định phạm vi bài toán phù hợp SAP Datasphere

> **Trọng tâm bài học:** Chọn phạm vi Datasphere bằng một hồ sơ nối câu hỏi nghiệp vụ với nguồn, ngữ nghĩa, quyền và điều kiện vận hành có thể kiểm chứng. **Nguyên tắc cốt lõi:** Chứng minh đúng grain, tập khóa và số có đơn vị trước khi nhận phương án; phần chưa có bằng chứng phải giữ trạng thái chưa xác minh, không dùng một tổng khớp để phê duyệt cả giải pháp.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt vai trò Datasphere, SAC, BW/4HANA và BDC để tách phần phân tích khỏi xử lý giao dịch hoặc quy trình planning mới.
2. Lập hợp đồng actual/plan gồm grain, khóa, kỳ, currency, phiên bản và tập người dùng được phép.
3. Đánh giá một đường lấy dữ liệu theo đúng source/release/object/interface/mode, thay vì chỉ theo tên hệ thống.
4. Tính bộ số của DS-FIT-01 và phát hiện plan bị nhân, mất dòng 0, thiếu mapping hoặc sai lệch bù trừ.
5. Chọn giả thuyết federation hoặc replication kèm yêu cầu lịch sử, độ tươi và chủ xử lý ngoại lệ, không suy SLA từ fixture nhỏ.
6. Viết quyết định fit/no-fit có điều kiện, chỉ rõ cửa còn thiếu, phạm vi chưa nhận và bằng chứng cần có để thử lại.

Một yêu cầu “đưa dữ liệu SAP lên cloud để có một dashboard” chưa đủ để chọn SAP Datasphere. Phải biết người dùng cần quyết định gì, số liệu đến từ đâu, cần giữ ngữ nghĩa nào, được phép sao chép và chia sẻ tới đâu, chậm tối đa bao lâu và ai chịu trách nhiệm khi số liệu không khớp.

Trong chương **Không gian Datasphere** của module **SAP Data Analytics**, bài này chốt phạm vi trước khi thiết kế spaces, cấu hình kết nối hay mô hình hóa. Đầu ra là một hồ sơ chọn hướng có bằng chứng: phần nên thử bằng Datasphere, phần cần làm rõ và phần không thuộc lời giải. Không coi quyết định thử nghiệm là phê duyệt triển khai hoặc nghiệm thu sản xuất.

> **Giới hạn thực hành:** Tất cả mã hệ thống, công ty, chứng từ, người dùng, bảng và thời gian bên dưới là dữ liệu tổng hợp. Tên nguồn như SRC_SALES_V1 là nhãn hợp đồng của tình huống, không phải CDS view, bảng chuẩn hoặc API SAP có sẵn. Bài không đăng nhập tenant, tạo space, cấp quyền, nạp dữ liệu SAP thật hoặc chạy truy vấn lên hệ thống nguồn.

## 1. Chọn đúng phần việc của Datasphere

### 1.1. Một lớp dữ liệu có ngữ nghĩa, không chỉ một nơi lưu bảng

[SAP Learning: Describing SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/describing-sap-datasphere_b2460800-7b02-4d79-b9b5-6394f0478066) định vị Datasphere cho tích hợp, mô hình hóa ngữ nghĩa và kho dữ liệu trên cloud, kết hợp dữ liệu SAP với non-SAP. Với bài học này, điểm đáng quan tâm là khả năng tạo một lớp dữ liệu tái sử dụng cho nhiều cách tiêu thụ, thay vì tính lại một chỉ tiêu khác nhau trong từng workbook.

Một bài toán có cơ sở để xem xét Datasphere khi có nhu cầu như:

- Kết hợp doanh số đã ghi nhận từ SAP với kế hoạch được duyệt từ một nguồn khác.
- Giữ được dấu, loại tiền, kỳ tài chính và khóa chứng từ trong đường đối chiếu.
- Dùng chung định nghĩa chỉ tiêu cho báo cáo quản trị và một nhóm phân tích.
- Phân rõ nhóm sở hữu nguồn, nhóm sở hữu mô hình và nhóm được phép tiêu thụ.
- Thực hiện một mẫu truy cập hoặc sao chép dữ liệu được nguồn hỗ trợ, có thể vận hành và kiểm chứng.

Những điểm này là lý do xem xét, không phải lời hứa công cụ tự giải quyết. Datasphere không thể tự biết một dòng âm là đảo doanh thu hay một trường tiền là doanh thu trước thuế nếu hợp đồng nguồn chưa nói rõ. Một association được khai báo cũng không thay thế việc chứng minh khóa chiều duy nhất trên dữ liệu.

### 1.2. Phân biệt Datasphere, SAC, BW/4HANA và BDC

| Thành phần | Vai trò cần phân biệt trong quyết định phạm vi | Điều không được suy ra |
|---|---|---|
| SAP S/4HANA hoặc ứng dụng nguồn | Sở hữu chứng từ và quy trình ghi nhận nghiệp vụ | Một nhu cầu phân tích cho phép sửa chứng từ qua lớp dữ liệu |
| SAP Datasphere | Tích hợp, kết hợp và mô hình hóa dữ liệu để tạo lớp phân tích có thể dùng lại | Mọi bảng SAP đều là nguồn trích xuất được hỗ trợ hoặc mọi yêu cầu thời gian đều đạt |
| SAP Analytics Cloud (SAC) | Phân tích, trình bày và các nhu cầu planning phù hợp với sản phẩm | Đưa bảng vào Datasphere tự tạo quy trình nhập, phê duyệt và ghi ngược kế hoạch hoàn chỉnh |
| SAP BW/4HANA hiện có | Có thể đang sở hữu logic, lịch sử, chuỗi nạp và truy vấn đã được nghiệm thu | Bắt buộc viết lại toàn bộ chỉ vì thêm Datasphere |
| SAP Business Data Cloud (BDC) | Bối cảnh nền tảng gồm các thành phần và sản phẩm dữ liệu liên quan | BDC là tên thay thế đơn giản cho một space hoặc mọi nội dung đều có sẵn trong tenant |

SAP mô tả SAC là giải pháp kết hợp BI và planning trong [What Is SAP Analytics Cloud?](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/449cc17118304d73b2d50d562eff50a5.html). Vì thế, yêu cầu “đọc actual và so kế hoạch” khác yêu cầu “cho người dùng nhập và phê duyệt kế hoạch”; yêu cầu thứ hai cần một thiết kế planning riêng.

Theo [Outlining the Architecture of SAP Business Data Cloud](https://learning.sap.com/courses/introducing-sap-business-data-cloud/outlining-the-architecture-of-sap-business-data-cloud_e0e3df7e-a215-4d80-8c8f-5f9689293dac), BDC không phải một sản phẩm phần mềm đơn lẻ; Datasphere, HANA Cloud và SAC là những thành phần được đặt trong kiến trúc đó. Khi xem xét data product được cung cấp sẵn, phải kiểm đúng nội dung, nguồn và quyền sử dụng hiện có. Không lấy sơ đồ kiến trúc làm bằng chứng rằng một tenant đã được cấp hoặc đã cài một sản phẩm dữ liệu cụ thể.

Với BW/4HANA, cần kiểm khả năng tái sử dụng trước khi thiết kế lại. [SAP BTP Integration Architecture Guide: SAP BW/4HANA for On-Premise and Hybrid Scenarios](https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/using-sap-bw-4hana) nêu các hướng liên quan tái sử dụng mô hình và kết nối với Datasphere. Bài này không quyết định lộ trình chuyển đổi BW. Nếu một BW Query đã đáp ứng chính xác yêu cầu hiện tại, hãy so phương án dùng lại nó với phương án thêm một lớp mới, bao gồm chi phí đối chiếu và vận hành phần thêm đó.

### 1.3. Ba kiểu kết luận khác nhau

Không buộc mọi đề xuất vào hai nhãn “dùng” hoặc “không dùng”.

1. **Phù hợp để làm PoC có điều kiện:** bài toán thuộc phạm vi phân tích; có cách lấy dữ liệu được phép và đủ giả thuyết để thử, nhưng runtime chưa được chứng minh.
2. **Chưa đủ căn cứ:** thiếu dữ liệu bắt buộc như đối tượng nguồn, chính sách sao chép, ngưỡng độ tươi hoặc chủ sở hữu chỉ tiêu. Chỉ định việc cần xác minh; không tự điền giả định thành sự thật.
3. **Ngoài phạm vi đề xuất hiện tại:** yêu cầu như sửa giao dịch nguồn hoặc quyết định tín dụng trong luồng giao dịch đồng bộ không thuộc sản phẩm báo cáo đang xét. Chuyển sang thiết kế phù hợp, không giải thích thành “Datasphere không bao giờ hỗ trợ tích hợp với hệ thống đó”.

Một yêu cầu có thể chứa cả ba phần. Ví dụ, báo cáo doanh thu theo kỳ phù hợp để thử, mô hình phân quyền còn chờ xác nhận và thao tác hủy hóa đơn nằm ngoài phạm vi.

## 2. Viết hợp đồng bài toán trước danh sách tính năng

### 2.1. Từ câu hỏi nghiệp vụ tới đối tượng phải bảo toàn

Câu hỏi cần trả lời trong tình huống DS-FIT-01:

> Với chứng từ đã ghi nhận của kỳ tài chính 011 năm 2026, actual của A100 và B200 so với phiên bản kế hoạch BUD01 là bao nhiêu theo từng loại tiền? Nhóm kinh doanh được xem đúng công ty của mình, có thể xem actual theo kênh và truy lại dòng chứng từ để giải thích chênh lệch.

Đây là bài toán phân tích dữ liệu, chưa phải bài toán ghi kế hoạch hoặc sửa doanh thu. Bảng điều kiện sau biến câu hỏi thành phạm vi có thể nghiệm thu.

| Thành phần hợp đồng | Quyết định trong tình huống | Bằng chứng cần thu khi thử thật |
|---|---|---|
| Quyết định kinh doanh | Xác định công ty/tiền tệ lệch kế hoạch và dòng actual đóng góp | Chủ chỉ tiêu xác nhận cách đọc chênh lệch |
| Actual | Dòng chứng từ POSTED, giữ dấu, không loại dòng 0 | Ngữ nghĩa trạng thái và trường tiền tại đối tượng nguồn |
| Phạm vi | ERP_A, client 100, năm 2026, kỳ 011; A100/B200 | Bộ lọc và tập khóa nguồn đã được phê duyệt |
| Loại tiền | Tiền giao dịch; USD/EUR báo riêng | Liên kết amount/currency và scale |
| Kế hoạch | Một giá trị mỗi công ty/kỳ/tiền tệ/version BUD01 | Chủ kế hoạch, trạng thái duyệt và khóa duy nhất |
| Kênh | Tra từ bảng mapping của nghiệp vụ theo công ty + khách hàng | Mapping có phiên bản, độ phủ và người sửa lỗi |
| Độ tươi | Tại lúc xem, dữ liệu actual đầy đủ tới mốc nguồn cách không quá 45 phút | Mốc nguồn được chấp nhận, không chỉ giờ bắt đầu refresh |
| Đáp ứng | Mục tiêu thử p95 không quá 5 giây cho tập truy vấn thống nhất | Kịch bản tải và phép đo; đây chưa phải cam kết sản phẩm |
| Quyền | U_A chỉ A100; U_AB được A100/B200 | Chính sách độc lập với kết quả quan sát và danh tính hiệu lực |
| Sản phẩm ra | Bộ actual/plan/variance theo công ty–tiền tệ; actual theo kênh; dấu vết dòng | Kết quả nguồn, mô hình và nơi tiêu thụ đối chiếu được |

Các ngưỡng 45 phút và 5 giây là yêu cầu tự đặt cho case, không phải hạn mức hay SLA do SAP công bố.

### 2.2. Không dùng “grain” như một nhãn hình thức

**Grain** là điều một dòng đại diện. Nó quyết định được phép join và cộng như thế nào.

- Actual: một dòng chứng từ trong một hệ thống/client/công ty/năm, xác định thêm DOCUMENT và ITEM.
- Plan: một giá trị cho một công ty, năm/kỳ, currency và phiên bản.
- Mapping kênh: một khách hàng trong phạm vi công ty tại phiên bản mapping được chốt.
- Báo cáo actual/plan: một nhóm công ty, năm/kỳ, currency và version kế hoạch.

Một file kế hoạch có một dòng A100/USD không thể ghép vào từng dòng actual rồi cộng cột plan như tiền giao dịch. Cả hai bảng đều có cột COMPANY và CURRENCY nhưng không cùng grain. Đây là vấn đề mô hình của bài toán, không được giải quyết bằng việc chuyển mọi bảng sang một space.

### 2.3. Điều kiện bắt buộc, điều kiện tối ưu và điều chưa biết

Chia các yêu cầu để tránh dùng điểm mạnh giao diện bù cho lỗi dữ liệu hoặc quyền.

| Loại | Ví dụ | Cách xử lý |
|---|---|---|
| Bắt buộc | Đúng phạm vi quyền; không nhân/mất khóa actual; không trộn USD/EUR | Một mục không đạt thì chưa nhận sản phẩm |
| Tối ưu sau cửa đúng | Ít bước thao tác, tái sử dụng mô hình, tốc độ drill-down | So sánh khi các phương án đã giữ ngữ nghĩa |
| Chưa biết cần xác minh | Đối tượng cụ thể có delta không; hạn mức tenant; chi phí vận hành | Ghi chủ việc và bằng chứng còn thiếu, không ghi đạt |
| Ngoài phạm vi | Hủy chứng từ, cập nhật hạn mức giao dịch, nhập kế hoạch | Tách khỏi sản phẩm báo cáo hiện tại |

Không tính một điểm tổng kiểu 8/10 rồi bỏ qua hai lỗi quyền hoặc sao chép dữ liệu không được phép. Những điều đó là cửa dừng, không phải điểm có thể bù.

## 3. Kiểm tra khả năng lấy dữ liệu theo đúng đường đọc

### 3.1. Tên hệ nguồn chưa đủ xác nhận kết nối

[SAP Learning: Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91) trình bày connection theo space và các cách cấp dữ liệu liên quan. [Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US) là nơi tra tính năng theo loại kết nối. Do đó, hồ sơ nguồn phải cụ thể hơn một ô “S/4HANA: có hỗ trợ”.

Mỗi đường lấy dữ liệu cần trả lời:

- Nguồn là sản phẩm và release nào, cloud hay on-premise?
- Đối tượng là CDS extraction, service, view được expose, bảng dữ liệu hay nội dung đã mô hình ở BW?
- Dùng connection type nào và tính năng nào của connection đó?
- Đọc remote, snapshot hay initial + delta? Có hỗ trợ cho đúng đối tượng không?
- Ngữ nghĩa trường, khóa, cập nhật/xóa và mốc dữ liệu lấy từ tài liệu hoặc chủ nguồn nào?
- Thành phần kết nối, danh tính kỹ thuật và hạn chế mạng đã được bên có quyền xác nhận chưa?
- Được phép đưa những trường nào vào cloud và giữ bao lâu?

Đối với S/4HANA, kiểm trang nguồn phù hợp như [SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a49a1e3cc50f4af89711d8306bdd8f26.html?locale=en-US&state=PRODUCTION&version=cloud), cùng prerequisite của đường được chọn. Không coi một annotation hoặc việc thấy tên view trong danh mục là bằng chứng đủ về mọi chế độ trích xuất, delta và quyền sử dụng.

Trong DS-FIT-01, chưa có đối tượng SAP thật. Ta chỉ có hợp đồng dữ liệu SRC_SALES_V1. Vì vậy kết luận nguồn ở mức thiết kế là **ứng viên chờ ánh xạ và xác minh**, không phải “đã xác nhận CDS X hỗ trợ delta”.

### 3.2. Federation và replication là hai đánh đổi, không phải hai mức chất lượng

[SAP Learning: Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f) phân biệt đọc dữ liệu ở nguồn bằng remote table với đọc bản sao đã được replicate. [Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2) mô tả các kiểu nạp của replication flow. Khả năng cụ thể vẫn phải tra đúng loại nguồn và đối tượng.

| Phương án | Điều cần chứng minh cho DS-FIT-01 | Không được mặc định |
|---|---|---|
| Đọc remote/federation | Đúng tập dữ liệu, tải lên nguồn chấp nhận được, phản hồi phù hợp, xử lý khi nguồn không sẵn sàng | Không sao chép bảng đồng nghĩa không có dữ liệu ra khỏi nguồn hoặc không cần chính sách |
| Snapshot có lịch | Đủ phạm vi tại mốc được chấp nhận, có lịch sử trạng thái, độ tươi đáp ứng 45 phút | Một snapshot mới luôn đồng bộ với mapping và plan |
| Initial + delta | Baseline đầy đủ, thay đổi sau baseline đúng khóa và đúng thứ tự xử lý theo cơ chế hỗ trợ, retry không nhân dòng | Có chữ delta nghĩa mọi nguồn/mọi thay đổi đều được tự động xử lý đúng |
| Kết hợp | Phân rõ phần được lưu và phần đọc remote; truy vấn tái lập và quyền ở mỗi đường | Hai phần luôn cùng một thời điểm chỉ vì nằm trong một mô hình |

Trong case, actual cần đọc lặp cho nhiều nhóm và phải giữ một bộ dữ liệu đối chiếu đã chấp nhận. Ta **ưu tiên thử** bản actual được nạp theo cơ chế nguồn hỗ trợ; mapping và plan dùng phiên bản đã khóa. Đây là lựa chọn thiết kế để thử, không phải quy tắc mọi bài toán nên replicate.

Một phương án federation vẫn có thể tốt hơn nếu hạn chế sao chép và nguồn đáp ứng đủ. Ngược lại, nếu dữ liệu không được phép ra cloud dưới bất kỳ hình thức nào cho người dùng này, gọi nó là federation không tự biến đường đọc thành hợp lệ.

### 3.3. Không nhầm giữ bản hiện tại với giữ lịch sử nghiệp vụ

Giả sử nguồn thay ngày ghi nhận của một dòng từ kỳ 011 sang kỳ 012. Một bảng đích phản ánh trạng thái hiện tại có thể chuyển dòng khỏi kỳ 011 theo đúng hợp đồng hiện tại. Nhưng báo cáo “số đã công bố ngày 30/11” có thể cần bản lịch sử hoặc một snapshot đã khóa.

Do đó hồ sơ phải hỏi rõ:

- Cần xem trạng thái mới nhất hay kết quả tại một thời điểm chốt?
- Khi nguồn sửa quá khứ, báo cáo có được thay đổi không?
- Có cần giữ phiên bản mapping, plan và mô hình cùng với dữ liệu không?
- Phạm vi lưu trữ và chính sách dữ liệu có cho phép lịch sử đó không?

Không hứa “bật delta là có lịch sử” hoặc “remote luôn cho đúng số đã công bố trước đây”. Đó là hai yêu cầu khác nhau.

## 4. Đặt quyền sở hữu và ranh giới dữ liệu trước spaces

### 4.1. Space là môi trường làm việc, không phải một vai trò kinh doanh

[SAP Learning: Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2) mô tả space như môi trường làm việc có quản lý tài nguyên, đối tượng và quyền theo phạm vi. Ở bước chọn phạm vi, chỉ cần xác định ai sở hữu cái gì; chưa cần quyết định bao nhiêu space, quota hoặc cấu hình cụ thể.

Trong DS-FIT-01:

| Trách nhiệm | Người/nhóm giả lập chịu trách nhiệm | Bằng chứng phải chấp nhận |
|---|---|---|
| Ý nghĩa actual và trạng thái POSTED | Chủ dữ liệu tài chính | Định nghĩa trường tiền, kỳ, đảo và dòng 0 |
| Dữ liệu nguồn được phép lấy | Chủ hệ nguồn | Object, giao diện, trường và tập lọc đã duyệt |
| Mapping khách hàng → kênh | Chủ dữ liệu kinh doanh | Khóa công ty + khách, phiên bản và xử lý C99 |
| Plan BUD01 | Nhóm lập kế hoạch | Phiên bản duyệt, khóa duy nhất và đơn vị tiền |
| Chính sách U_A/U_AB | Chủ dữ liệu cùng quản trị bảo mật | Công ty được phép cho từng danh tính và từng đường tiêu thụ |
| Mô hình đối chiếu | Nhóm sản phẩm dữ liệu | Công thức, key checks, ngoại lệ và kiểm hồi quy |
| Độ tươi và lỗi nạp | Nhóm vận hành được chỉ định | Mốc dữ liệu được chấp nhận, cảnh báo, cách thử lại |
| Nghiệm thu báo cáo | Đại diện người dùng | Đầu ra đúng câu hỏi, không chỉ “mở được story” |

Nếu không ai nhận trách nhiệm mapping, thiết kế chưa sẵn sàng. Tạo một space tên SALES không khiến việc C99 thiếu kênh có chủ xử lý.

### 4.2. Ba lớp quyền phải ghi tách

1. **Quyền thực hiện chức năng:** ai được mô hình hóa, tích hợp hoặc quản trị?
2. **Quyền truy cập đối tượng và đường tiêu thụ:** ai được dùng mô hình cụ thể qua ứng dụng cụ thể?
3. **Quyền trên dòng:** trong mô hình đó, người này được thấy công ty hoặc lát dữ liệu nào?

[SAP Learning: Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3) mô tả DAC cho row-level security và việc áp vào đối tượng được hỗ trợ. Bài này chỉ xác định chính sách và kiểm kỳ vọng, không thực hiện các bước tạo hoặc thay quyền.

Cần hỏi rõ quyền nguồn và quyền tại sản phẩm dữ liệu có được ánh xạ bằng cơ chế nào. Không mặc định khi sao chép dữ liệu thì vai trò người dùng nguồn cũng đi theo. Riêng tài liệu [Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST) nói về trường hợp nội dung qua BDC và việc quyền từ nguồn không được nhập theo dữ liệu; không suy diễn rằng mọi đường kết nối khác đều có cùng cơ chế.

Hai báo cáo có số khác nhau có thể đều đúng nếu phạm vi người dùng khác. Ngược lại, hai tổng bằng nhau không chứng minh đúng quyền nếu một dòng bị mất được bù bằng một dòng ngoài phạm vi.

### 4.3. Bản sao và bản xuất có audience riêng

Một mô hình bảo vệ đúng không tự chứng minh file Excel đã lưu, bản xuất hoặc dữ liệu được nhập sang công cụ khác có cùng chính sách. Trong phạm vi chọn hướng:

- Xác định sản phẩm được tiêu thụ live hay tạo bản sao.
- Nêu rõ ai được giữ và nhận bản sao.
- Chỉ đưa các trường cần cho câu hỏi và được phê duyệt.
- Xác định thời hạn giữ và người chịu trách nhiệm thu hồi theo chính sách.
- Không dùng việc ẩn cột hoặc slicer làm bằng chứng kiểm soát truy cập.

Nếu chính sách cấm xuất dữ liệu chi tiết, thiết kế PoC phải dùng fixture hoặc đầu ra tổng hợp đã được duyệt. Không mở rộng việc đọc dữ liệu thật chỉ để có thêm bằng chứng.

## 5. Fixture tự chứa để kiểm phạm vi DS-FIT-01

### 5.1. Hợp đồng dữ liệu actual

Mọi dòng sau có SOURCE = ERP_A và CLIENT = 100. Mỗi ROW_ID là nhãn học tập; khóa chứng từ đầy đủ là SOURCE, CLIENT, COMPANY, FY, DOCUMENT; khóa dòng thêm ITEM. AMOUNT và COST cùng loại tiền giao dịch, giữ dấu. Trong fixture, một DOCUMENT chỉ thuộc một kỳ và currency; đây là giả định của bộ số, không phải khẳng định cho mọi nguồn SAP.

S1 là phiên bản dữ liệu học tập được chủ nguồn giả lập xác nhận đầy đủ tới mốc 09:50 ngày 30/11/2026, giờ UTC+07. Mọi chứng từ đều thuộc bộ S1. Chọn POSTED, FY = 2026, PERIOD = 011 và công ty được phép. Không suy kỳ tài chính từ tháng của một ngày.

| ROW_ID | COMPANY | FY | PERIOD | STATE | DOCUMENT | ITEM | CUSTOMER | CURRENCY | AMOUNT | COST |
|---|---|---:|---|---|---|---|---|---|---:|---:|
| L01 | A100 | 2026 | 011 | POSTED | D001 | 10 | C01 | USD | 1000 | 650 |
| L02 | A100 | 2026 | 011 | POSTED | D001 | 20 | C02 | USD | 200 | 120 |
| L03 | A100 | 2026 | 011 | POSTED | D002 | 10 | C01 | USD | -100 | -60 |
| L04 | A100 | 2026 | 011 | POSTED | D003 | 10 | C02 | USD | 0 | 0 |
| L05 | A100 | 2026 | 011 | POSTED | D004 | 10 | C99 | USD | 300 | 210 |
| L06 | A100 | 2026 | 011 | POSTED | D005 | 10 | C01 | EUR | 400 | 260 |
| L07 | B200 | 2026 | 011 | POSTED | D006 | 10 | C03 | USD | 500 | 325 |
| L08 | B200 | 2026 | 011 | POSTED | D007 | 10 | C04 | USD | 250 | 150 |
| L09 | B200 | 2026 | 011 | POSTED | D008 | 10 | C03 | USD | -50 | -30 |
| L10 | B200 | 2026 | 011 | POSTED | D009 | 10 | C04 | EUR | 200 | 130 |
| L11 | A100 | 2026 | 011 | DRAFT | D010 | 10 | C01 | USD | 999 | 700 |
| L12 | A100 | 2026 | 010 | POSTED | D011 | 10 | C01 | USD | 150 | 100 |
| L13 | A100 | 2025 | 011 | POSTED | D012 | 10 | C01 | USD | 800 | 500 |
| L14 | C300 | 2026 | 011 | POSTED | D013 | 10 | C05 | USD | 900 | 600 |

L03 và L09 là các dòng đảo/giảm đã được hợp đồng fixture cho phép, phải giữ dấu âm. Không lấy trị tuyệt đối để “doanh thu luôn dương”. L04 bằng 0 vẫn là một dòng và một chứng từ trong độ phủ dữ liệu.

### 5.2. Mapping kênh và kế hoạch

Mapping M1 có đúng một dòng cho mỗi cặp COMPANY/CUSTOMER sau:

| COMPANY | CUSTOMER | CHANNEL |
|---|---|---|
| A100 | C01 | ONLINE |
| A100 | C02 | STORE |
| B200 | C03 | ONLINE |
| B200 | C04 | PARTNER |
| C300 | C05 | ONLINE |

Không có A100/C99. Trong sản phẩm actual, giữ L05 với trạng thái MISSING_CHANNEL và nhóm hiển thị “Chưa phân loại”, không đổi CUSTOMER và không loại dòng. Đây là một ngoại lệ chất lượng đã biết, không phải lỗi kết nối.

Kế hoạch BUD01 đã duyệt có bốn dòng. Mọi dòng có FY = 2026, PERIOD = 011, VERSION = BUD01. Khóa đủ gồm COMPANY, FY, PERIOD, CURRENCY, VERSION.

| PLAN_ID | COMPANY | CURRENCY | PLAN_AMOUNT |
|---|---|---|---:|
| P01 | A100 | USD | 1500 |
| P02 | A100 | EUR | 450 |
| P03 | B200 | USD | 650 |
| P04 | B200 | EUR | 180 |

Kế hoạch **không có kênh**, không có khách hàng và không phải dữ liệu từng dòng chứng từ. Do đó sản phẩm được phê duyệt trong case chỉ cho actual/plan ở công ty–currency. Drill-down actual theo kênh được phép, nhưng không tự sinh plan kênh bằng cách chia đều hoặc lặp nguyên plan công ty.

### 5.3. Hai phạm vi người dùng giả lập

| Danh tính | Công ty được phép | Tập khóa actual của lượt chính | Chứng từ |
|---|---|---|---:|
| U_A | A100 | L01–L06 | 5 |
| U_AB | A100, B200 | L01–L10 | 9 |

Đây là ma trận được chủ dữ liệu giả lập duyệt độc lập; không phải kết quả suy ngược từ báo cáo. U_AB không có C300. L11 bị loại do DRAFT, L12 do kỳ, L13 do năm, L14 do công ty. Bốn nguyên nhân khác nhau, không được gọi chung là “quyền đã lọc hết”.

### 5.4. Bộ số actual phải khớp

| COMPANY | CURRENCY | Số dòng | Chứng từ | AMOUNT | COST | MARGIN = AMOUNT − COST |
|---|---|---:|---:|---:|---:|---:|
| A100 | USD | 5 | 4 | 1400 | 920 | 480 |
| A100 | EUR | 1 | 1 | 400 | 260 | 140 |
| B200 | USD | 3 | 3 | 700 | 445 | 255 |
| B200 | EUR | 1 | 1 | 200 | 130 | 70 |

U_A có 6 dòng, 5 chứng từ. U_AB có 10 dòng, 9 chứng từ. Không cộng 1400 USD với 400 EUR thành “1800 doanh thu”. Số dòng và số chứng từ có thể cộng qua các nhóm chỉ khi đã xác nhận các tập khóa rời nhau như fixture; không biến điều đó thành quy tắc cho một mô hình bất kỳ.

Kiểm tổng phụ cho U_AB:

- USD: AMOUNT = 2100, COST = 1365, MARGIN = 735; phần dương của AMOUNT = 2250, phần âm = -150, tổng trị tuyệt đối = 2400.
- EUR: AMOUNT = 600, COST = 390, MARGIN = 210.
- Tỷ lệ margin USD = 735/2100 = 35%; EUR = 210/600 = 35%. Hai tỷ lệ tình cờ cùng 35% không cho phép cộng hai loại tiền.
- Actual theo kênh A100/USD: ONLINE = 900, STORE = 200, MISSING_CHANNEL = 300; tổng vẫn 1400.
- Actual theo kênh B200/USD: ONLINE = 450, PARTNER = 250; tổng 700.
- Mapping thiếu có đúng một khóa actual L05, giá trị 300 USD. Giữ nó giúp tổng đầy đủ nhưng chưa đáp ứng yêu cầu “mọi dòng đều có kênh”.

### 5.5. Kết quả actual/plan ở đúng grain

Định nghĩa: VARIANCE = ACTUAL − PLAN; ACHIEVEMENT = ACTUAL / PLAN nếu PLAN khác 0. Thiếu plan khác plan bằng 0; fixture gốc không có hai ngoại lệ đó nhưng phải ghi cách xử lý trong hồ sơ thật.

| COMPANY | CURRENCY | ACTUAL | PLAN BUD01 | VARIANCE | ACHIEVEMENT |
|---|---|---:|---:|---:|---:|
| A100 | USD | 1400 | 1500 | -100 | 93.3333% |
| A100 | EUR | 400 | 450 | -50 | 88.8889% |
| B200 | USD | 700 | 650 | 50 | 107.6923% |
| B200 | EUR | 200 | 180 | 20 | 111.1111% |

Muốn tổng theo currency cho U_AB, cộng actual và plan trong từng currency rồi tính lại:

- USD: 2100/2150, variance -50, achievement khoảng 97.6744%.
- EUR: 600/630, variance -30, achievement khoảng 95.2381%.

Không cộng hoặc lấy trung bình bốn tỷ lệ trong bảng. Không diễn giải tỷ lệ đạt kế hoạch như tỷ lệ lợi nhuận; hai measure có tử/mẫu khác nhau.

### 5.6. Vì sao một phép ghép làm case mất tính phù hợp?

Giả sử ghép plan vào mỗi dòng actual rồi cộng PLAN_AMOUNT:

- A100/USD có 5 dòng actual nên plan bị cộng thành 5 × 1500 = 7500.
- B200/USD có 3 dòng actual nên plan bị cộng thành 3 × 650 = 1950.
- Tổng plan USD sai là 9450, thay vì 2150.

Đây không chứng minh Datasphere không phù hợp. Nó chứng minh một thiết kế mô hình không giữ grain. Đề xuất đúng là tổng hợp actual về công ty–currency cho sản phẩm so plan, kiểm plan duy nhất ở khóa đó và ghép hai tập đúng mức. Vẫn giữ actual chi tiết riêng để truy vết.

Một biến thể khác dùng inner join mapping kênh làm mất L05. A100/USD còn 1100, cost 710, margin 390; variance so plan thành -400 thay vì -100. Không thể dùng số sai đó để quyết định công ty kém kế hoạch. Phải phát hiện trước khi đánh giá trải nghiệm dashboard hay hiệu năng.

## 6. Oracle độc lập cho phần tính toán, không cần tenant

Đoạn JavaScript sau chỉ sử dụng hằng số tổng hợp trong bài, không đọc file, không gọi mạng và không kết nối SAP. Có thể chạy bằng Node hoặc console học tập được phép. Nó kiểm phần số học và phạm vi của fixture, không chứng minh một connector, DAC hoặc mô hình Datasphere đã hoạt động.

Các số tiền đều là số nguyên nhỏ trong fixture; không lấy lựa chọn kiểu Number ở đây thay thiết kế precision/scale cho tiền có phần thập phân trên dữ liệu sản xuất.

```javascript
const raw = [
  ["L01","A100",2026,"011","POSTED","D001","10","C01","USD",1000,650],
  ["L02","A100",2026,"011","POSTED","D001","20","C02","USD",200,120],
  ["L03","A100",2026,"011","POSTED","D002","10","C01","USD",-100,-60],
  ["L04","A100",2026,"011","POSTED","D003","10","C02","USD",0,0],
  ["L05","A100",2026,"011","POSTED","D004","10","C99","USD",300,210],
  ["L06","A100",2026,"011","POSTED","D005","10","C01","EUR",400,260],
  ["L07","B200",2026,"011","POSTED","D006","10","C03","USD",500,325],
  ["L08","B200",2026,"011","POSTED","D007","10","C04","USD",250,150],
  ["L09","B200",2026,"011","POSTED","D008","10","C03","USD",-50,-30],
  ["L10","B200",2026,"011","POSTED","D009","10","C04","EUR",200,130],
  ["L11","A100",2026,"011","DRAFT","D010","10","C01","USD",999,700],
  ["L12","A100",2026,"010","POSTED","D011","10","C01","USD",150,100],
  ["L13","A100",2025,"011","POSTED","D012","10","C01","USD",800,500],
  ["L14","C300",2026,"011","POSTED","D013","10","C05","USD",900,600]
].map(([id,company,fy,period,state,doc,item,customer,currency,amount,cost]) =>
  ({source:"ERP_A",client:"100",id,company,fy,period,state,
    doc,item,customer,currency,amount,cost}));
const policies = {U_A:["A100"], U_AB:["A100","B200"]};
const mapping = [
  ["A100","C01","ONLINE"], ["A100","C02","STORE"],
  ["B200","C03","ONLINE"], ["B200","C04","PARTNER"],
  ["C300","C05","ONLINE"]
];
const plan = [
  {company:"A100",currency:"USD",amount:1500},
  {company:"A100",currency:"EUR",amount:450},
  {company:"B200",currency:"USD",amount:650},
  {company:"B200",currency:"EUR",amount:180}
]; // All plan rows: FY=2026, PERIOD=011, VERSION=BUD01.
const key = r => JSON.stringify(
  [r.source,r.client,r.company,r.fy,r.doc,r.item]);
const docKey = r => JSON.stringify(
  [r.source,r.client,r.company,r.fy,r.doc]);
const groupKey = r => JSON.stringify([r.company,r.currency]);
const assert = (ok,label) => {if (!ok) throw new Error(label);};
const close = (a,b,label) => assert(Math.abs(a-b)<1e-9,label);
const scope = user => {
  assert(Object.hasOwn(policies,user),"unknown simulated user");
  return raw.filter(r => policies[user].includes(r.company)
    && r.fy===2026 && r.period==="011" && r.state==="POSTED");
};
function controls(rows) {
  const keys = rows.map(key);
  assert(new Set(keys).size===keys.length,"duplicate line key");
  assert(rows.every(r => r.amount!==null && r.cost!==null),
    "incomplete money");
  return {
    lines:rows.length, docs:new Set(rows.map(docKey)).size,
    net:rows.reduce((s,r)=>s+r.amount,0),
    cost:rows.reduce((s,r)=>s+r.cost,0),
    abs:rows.reduce((s,r)=>s+Math.abs(r.amount),0)
  };
}
function compare(user) {
  const rows = scope(user), result = [];
  for (const p of plan.filter(p=>policies[user].includes(p.company))) {
    const actualRows = rows.filter(r=>groupKey(r)===groupKey(p));
    const c = controls(actualRows);
    result.push({...p,actual:c.net,cost:c.cost,lines:c.lines,
      margin:c.net-c.cost,variance:c.net-p.amount,
      achievement:p.amount===0 ? null : c.net/p.amount});
  }
  return result;
}
const a=scope("U_A"), ab=scope("U_AB");
assert(controls(a).lines===6 && controls(a).docs===5,"U_A coverage");
assert(controls(ab).lines===10 && controls(ab).docs===9,"U_AB coverage");
const usd=ab.filter(r=>r.currency==="USD"), c=controls(usd);
assert(c.net===2100 && c.cost===1365 && c.abs===2400,"USD controls");
const eur=controls(ab.filter(r=>r.currency==="EUR"));
assert(eur.net===600 && eur.cost===390,"EUR controls");
const expected = [
  ["A100","USD",5,1400,920,1500,-100],
  ["A100","EUR",1,400,260,450,-50],
  ["B200","USD",3,700,445,650,50],
  ["B200","EUR",1,200,130,180,20]
];
const actual=compare("U_AB");
for (const [company,currency,lines,net,cost,p,v] of expected) {
  const r=actual.find(x=>x.company===company && x.currency===currency);
  assert(r && r.lines===lines && r.actual===net && r.cost===cost
    && r.amount===p && r.variance===v,"group "+company+"/"+currency);
}
const unmapped=ab.filter(r=>!mapping.some(
  m=>m[0]===r.company && m[1]===r.customer));
assert(unmapped.length===1 && unmapped[0].id==="L05"
  && unmapped[0].amount===300,"mapping exception");
const noL04=a.filter(r=>r.id!=="L04");
assert(noL04.length===5 && controls(noL04).docs===4,"zero row missing");
assert(controls(noL04.filter(r=>r.currency==="USD")).net===1400,
  "same amount does not prove coverage");
const badPlan=usd.reduce((s,r)=>s+plan.find(
  p=>groupKey(p)===groupKey(r)).amount,0);
assert(badPlan===9450,"plan repeated at wrong grain");
close(2100/2150*100,97.67441860465117,"USD achievement");
close(600/630*100,95.23809523809523,"EUR achievement");
const minutes=(later,earlier)=>(Date.parse(later)-Date.parse(earlier))/60000;
assert(minutes("2026-11-30T10:20:00+07:00",
  "2026-11-30T09:50:00+07:00")===30,"freshness at 10:20");
assert(minutes("2026-11-30T10:40:00+07:00",
  "2026-11-30T09:50:00+07:00")===50,"stale at 10:40");
console.table(actual);
console.log("DS-FIT-01 arithmetic and simulated scope PASS");
```

Hàm compare lặp theo danh mục plan đã chốt của fixture. Nó không phải giải pháp chung cho trường hợp actual có nhóm không có plan. Khi đưa tình huống đó vào hợp đồng thật, phải kiểm tập khóa nhóm hai chiều và giữ trạng thái NO_PLAN; không để việc lặp theo plan âm thầm loại một nhóm actual.

Tương tự, scope trong oracle chỉ mô phỏng chính sách để tạo kỳ vọng. Không dùng một hàm lọc JavaScript hoặc WHERE trên client thay cho kiểm soát truy cập Datasphere. Không có tenant thật trong bài để đánh giá cơ chế thực thi quyền.

## 7. Sản phẩm mẫu: kiến trúc và hồ sơ PoC DS-FIT-01

Sản phẩm đầu-cuối của case bắt đầu từ câu hỏi và hợp đồng ở mục 2, nhận bộ S1/M1/BUD01 cùng hai chính sách U_A/U_AB ở mục 5, rồi dùng oracle mục 6 để tạo kỳ vọng độc lập. Đầu ra hoàn chỉnh gồm bốn nhóm actual/plan ở mục 5.5, actual chi tiết và theo kênh để truy vết, bốn quyết định thiết kế dưới đây và phiếu DS-FIT-01 đã điền ở mục 8.2. Bộ này đủ bàn giao một quyết định chọn hướng có giới hạn; chưa thay cho triển khai hoặc nghiệm thu tenant.

### 7.1. Sơ đồ trách nhiệm logic

```mermaid
flowchart TD
    A["Actual từ đối tượng nguồn được duyệt"] --> D["Chốt batch, khóa và số kiểm soát"]
    B["Plan BUD01 có chủ sở hữu"] --> E["Kiểm khóa công ty, kỳ, tiền tệ, version"]
    C["Mapping kênh M1"] --> F["Kiểm duy nhất và độ phủ"]
    D --> G["Actual chi tiết giữ dấu và currency"]
    F --> G
    G --> H["Actual gộp công ty và currency"]
    E --> I["So actual với plan tại đúng grain"]
    H --> I
    G --> J["Actual theo kênh và truy vết chứng từ"]
    I --> K["Lớp tiêu thụ theo chính sách từng danh tính"]
    J --> K
    K --> L["Đối chiếu đầu ra, độ tươi và giới hạn"]
```

Đây là sơ đồ phạm vi và bằng chứng, không phải topology tenant hoặc cam kết các node tương ứng một-một với một loại object sản phẩm. Quyền phải được thiết kế ở các đối tượng thích hợp trước khi cho người dùng đọc; sơ đồ không có nghĩa đợi tới bước cuối mới bảo vệ dữ liệu.

### 7.2. Bốn quyết định thiết kế và hệ quả

**Quyết định 1: giữ actual chi tiết và một sản phẩm so plan riêng.** Người kinh doanh cần giải thích L05 đóng góp vào tổng, nhưng plan không có grain chứng từ. Tách hai sản phẩm giữ khả năng truy vết và tránh nhân plan. Không tạo một “siêu bảng” chứa mọi measure ở mọi grain rồi trông chờ công cụ tiêu thụ chọn đúng cách cộng.

**Quyết định 2: khóa phiên bản actual, mapping và plan khi đối chiếu.** S1/M1/BUD01 là bộ ngữ cảnh cho kết quả kỳ vọng. Nếu sửa mapping C99 hoặc đổi BUD02, đó là một lượt khác cần ghi version và kiểm lại, không tự đổi nhãn của kết quả cũ.

**Quyết định 3: giữ ngoại lệ mapping thay vì làm đẹp số.** L05 còn nguyên trong actual công ty, nhưng báo cáo theo kênh có MISSING_CHANNEL. Có thể chấp nhận một PoC về số actual/plan khi chủ nghiệp vụ đồng ý ghi ngoại lệ. Không nghiệm thu yêu cầu “phân tích kênh đầy đủ” khi dữ liệu chưa đủ.

**Quyết định 4: thử một đường tiêu thụ được hỗ trợ và kiểm bằng danh tính mục tiêu.** [Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294) mô tả analytic model phục vụ phân tích đa chiều với measure, dimension và các khả năng ngữ nghĩa. Vì thế PoC cần kiểm cách đầu ra được tiêu thụ theo đúng object/interface, không thay bằng SQL vào một artifact nội bộ rồi khẳng định đã chứng minh toàn bộ ngữ nghĩa.

### 7.3. Độ tươi là thuộc tính dữ liệu được chấp nhận

Timeline giả lập ngày 30/11/2026, UTC+07:

| Mốc | Sự kiện giả lập | Có đủ làm mốc độ tươi không? |
|---|---|---|
| 09:50 | Chủ nguồn xác nhận actual S1 đầy đủ tới mốc này | Là mốc dữ liệu đầu vào được chấp nhận của case |
| 10:02 | Bắt đầu nạp | Không, mới là giờ chạy |
| 10:05 | Kết thúc nạp kỹ thuật | Chưa đủ, còn kiểm đầy đủ và nhất quán |
| 10:08 | Kiểm S1/M1/BUD01 đạt các cửa đã quy định | Xác định bộ kết quả được phép dùng |
| 10:12 | Lớp tiêu thụ đọc bộ đã chấp nhận | Cho biết lượt đọc, không làm nguồn mới hơn |
| 10:18 | Một lần thử nạp mới bị lỗi | Không được thay mốc nguồn thành 10:18 |
| 10:20 | Người dùng xem | Tuổi nguồn là 30 phút, đạt yêu cầu 45 phút |
| 10:40 | Người dùng vẫn xem S1 | Tuổi nguồn 50 phút, không còn đạt 45 phút |

Thời điểm bấm refresh hay thời điểm hoàn tất một query không chứng minh dữ liệu đã bao gồm mọi giao dịch nguồn tới lúc đó.

Nếu ba nguồn không có một snapshot xuyên hệ thống chung, phải thỏa thuận cách chốt và giới hạn so sánh. Trong fixture đã có S1/M1/BUD01 nên phép tính xác định được. Trong triển khai, không hứa có giao dịch phân tán đồng bộ chỉ vì các nguồn được join trong Datasphere.

### 7.4. Hiệu năng, dung lượng và chi phí chưa thể suy ra từ fixture

Bộ 14 dòng giúp kiểm logic, không dùng để định cỡ hoặc ước giá. Hồ sơ PoC cần dữ liệu đại diện đã được phép hoặc số liệu dung lượng do chủ nguồn cung cấp:

- Số dòng ban đầu, tăng trưởng theo ngày và kích thước cột cần thiết.
- Số lần thay đổi và cách nguồn thể hiện cập nhật/xóa.
- Số người dùng đồng thời và nhóm truy vấn có filter/drill-down khác nhau.
- Tải lên hệ nguồn nếu federation; tải nạp và cửa sổ vận hành nếu replication.
- Nhu cầu lưu lịch sử, version mapping/plan và evidence.
- Tài nguyên và điều khoản thương mại thực tế của môi trường được cấp.

Mục tiêu p95 5 giây phải đo dưới điều kiện đã chốt, không suy từ một lần query nhanh. Nếu báo cáo đủ khóa và đúng số nhưng thiếu thời gian đáp ứng, có thể cần đổi mẫu truy cập hoặc tối ưu; không bỏ kênh, currency hay quyền chỉ để đạt con số.

## 8. Ma trận fit/no-fit và hồ sơ quyết định đã điền

### 8.1. Sáu cửa chọn hướng

| Cửa | Câu hỏi | Trạng thái của DS-FIT-01 khi chưa có tenant | Điều kiện để tiến |
|---|---|---|---|
| G1 — Mục đích | Đây có phải lớp dữ liệu phục vụ phân tích, không phải xử lý giao dịch nguồn? | Phù hợp về phạm vi actual/plan | Loại yêu cầu ghi ngược và hủy chứng từ |
| G2 — Nguồn và chính sách | Có object/interface được hỗ trợ và quyền đưa dữ liệu vào đường thiết kế? | Chưa xác minh nguồn thật | Chủ nguồn chấp nhận object, trường và cơ chế; chính sách dữ liệu được duyệt |
| G3 — Ngữ nghĩa | Grain, dấu, kỳ, currency, plan và mapping có hợp đồng? | Đủ để tính fixture, còn C99 | Giữ ngoại lệ; chưa nghiệm thu kênh đầy đủ |
| G4 — Quyền | Có kỳ vọng từng danh tính và bằng chứng trên đường tiêu thụ? | Kỳ vọng có, runtime chưa chạy | Hai người dùng thử được cấp sẵn đạt thiếu/thừa/giá trị |
| G5 — Số liệu và vận hành | Tập khóa, số tiền, batch và độ tươi có thể kiểm lại? | Số fixture tính được; runtime chưa chạy | Đối chiếu nguồn–mô hình–tiêu thụ và history chấp nhận |
| G6 — Tài nguyên và sở hữu | Có owner, phương án vận hành và chi phí được xác nhận? | Trách nhiệm giả lập có; năng lực/chi phí chưa xác minh | Hoàn tất thông tin định cỡ và người xử lý ngoại lệ |

Kết luận đúng là **phù hợp có điều kiện để thử nghiệm**, không phải sáu cửa đều PASS. Một cửa số học đạt trên fixture không làm cửa nguồn hoặc quyền thực tế tự đạt.

### 8.2. Phiếu DS-FIT-01

```text
Hồ sơ: DS-FIT-01, phiên bản thiết kế 1
Mục tiêu: actual so BUD01 theo công ty/currency; actual theo kênh;
          có bằng chứng truy vết dòng cho kỳ tài chính 011/2026.
Ngữ cảnh minh họa: ERP_A/100, S1/M1/BUD01, POSTED, UTC+07.
Phạm vi người dùng: U_A=A100; U_AB=A100+B200.
Actual chuẩn U_AB: 10 dòng, 9 chứng từ.
USD: actual 2100, plan 2150, variance -50.
EUR: actual 600, plan 630, variance -30.
Ngoại lệ dữ liệu: L05/A100/C99 chưa có kênh, 300 USD.
Hướng ưu tiên thử: lớp actual có kiểm soát và phiên bản chấp nhận;
                  tổng hợp actual rồi so plan cùng grain;
                  mô hình tiêu thụ với quyền đã được thiết kế.
Kết luận: FIT_FOR_POC_WITH_CONDITIONS.
Chưa xác minh: object/interface thật, policy sao chép, quyền runtime,
              độ tươi, tải, tài nguyên và chi phí.
Không thuộc phạm vi: ghi/hủy chứng từ; nhập/duyệt plan;
                    thay BW toàn doanh nghiệp; toàn bộ báo cáo sản xuất.
Điều kiện dừng: nguồn không được hỗ trợ/không được phép;
               không chứng minh đủ khóa hoặc quyền; chủ dữ liệu không nhận.
Điều kiện thử lại: có bằng chứng cho đúng cửa còn thiếu và version mới.
```

Đây là phiếu hoàn chỉnh cho mức bằng chứng hiện có, không có ô “kết quả tenant: PASS” bị điền trước. Trách nhiệm của người thiết kế là giữ điều chưa biết rõ ràng, không biến nó thành “sẽ xử lý khi triển khai”.

**Điều kiện chấp nhận đầu-cuối của sản phẩm mẫu:** các dòng sau kiểm riêng phần số học, phạm vi và quyết định. Mỗi biến thể bắt đầu lại từ fixture gốc, không cộng dồn với biến thể khác.

| Đầu vào đã chốt (Given) | Phép kiểm (When) | Đầu ra bắt buộc và quyết định (Then) |
|---|---|---|
| S1/M1/BUD01, FY 2026/kỳ 011, POSTED, U_AB mô phỏng | Kiểm duy nhất khóa actual/plan, đối chiếu dòng rồi gộp actual đúng grain trước so plan | Đúng L01–L10, 10 dòng/9 chứng từ; bốn nhóm mục 5.5; USD actual/plan/variance = 2100/2150/-50, EUR = 600/630/-30. Không tạo total tiền chéo currency |
| Cùng bộ đầu vào, mapping không có A100/C99 | Làm giàu giữ dòng rồi đối chiếu công ty và kênh | L05/300 USD còn nguyên, A100/USD vẫn 1400; kênh MISSING_CHANNEL = 300. Chỉ nhận phạm vi actual/plan có ghi ngoại lệ khi chủ nghiệp vụ đồng ý, chưa nhận kênh đầy đủ |
| Biến thể độc lập thiếu plan P03 | So tập khóa nhóm hai chiều trước tính variance và achievement | B200/USD giữ actual 700 cùng NO_PLAN; không công bố variance hoặc achievement như đã biết, không biến thiếu plan thành 0 và không bỏ nhóm |
| Xem S1 lúc 10:40 UTC+07; nguồn vẫn đầy đủ tới 09:50; object/interface thật và quyền runtime chưa xác minh | Tính tuổi nguồn và xét riêng các cửa G2/G4/G5 | Tuổi nguồn 50 phút vượt 45 phút; cửa độ tươi chưa đạt tại mốc đó. Giữ FIT_FOR_POC_WITH_CONDITIONS cho đề xuất, không điền runtime PASS hay đổi timestamp để hợp thức hóa |

Phép tính trên fixture và kiểm phần hồ sơ được ghi là bằng chứng học tập. Để nghiệm thu runtime, từng cửa cần kết quả quan sát trên đúng môi trường đã được phép, người xác nhận và chênh lệch so với kỳ vọng. Nếu một cửa bắt buộc thất bại, giữ ngoại lệ và thu hẹp hoặc dừng phương án theo hợp đồng, không mở rộng quyền hay sửa chứng từ nguồn để làm số khớp.

### 8.3. Bốn yêu cầu đi kèm và cách tách phạm vi

| Yêu cầu thêm | Quyết định trong hồ sơ này | Lý do cụ thể |
|---|---|---|
| Chỉ đổi màu và bố cục một story có nguồn đã đáp ứng | Không thêm Datasphere chỉ vì yêu cầu giao diện | Chưa có nhu cầu dữ liệu mới hoặc tái sử dụng ngữ nghĩa cần lớp thêm |
| Lệnh hủy chứng từ từ dashboard | Ngoài phạm vi sản phẩm actual/plan | Đây là thay đổi quy trình giao dịch và quyền tác động nguồn |
| Đọc bảng nội bộ không có căn cứ hỗ trợ vì “dễ lấy hơn” | Dừng đường đề xuất đó | Chưa qua cửa nguồn/chính sách; không bù bằng SQL nhanh |
| Tái sử dụng một BW Query đã khớp số và có quyền | So phương án dùng lại trước khi viết lại | Phần logic đã được nghiệm thu là tài sản cần đánh giá, không mặc định bỏ |

Không kết luận “không cần Datasphere” cho toàn doanh nghiệp từ một yêu cầu đổi màu. Quyết định chỉ áp dụng cho hợp đồng cụ thể và thời điểm đánh giá.

### 8.4. Bộ kiểm thử tối thiểu cho PoC được duyệt

Các ca độc lập, luôn trở lại fixture gốc trước mỗi biến thể:

| Ca | Thay đổi hoặc mục tiêu | Kỳ vọng bắt buộc | Quyết định nếu khác |
|---|---|---|---|
| F01 | U_A, lượt chính | Đúng L01–L06, 6 dòng/5 chứng từ, hai nhóm tiền | Chưa nhận; so danh tính, filter, snapshot và khóa |
| F02 | U_AB, lượt chính | Đúng L01–L10, 10 dòng/9 chứng từ | Không chỉ so tổng |
| F03 | U_A thử phạm vi B200 trong ca được duyệt | Không nhận dòng B200; ghi tập rỗng hoặc hành vi được hợp đồng quy định | Dừng nếu có dữ liệu vượt phạm vi, giữ bằng chứng tối thiểu |
| F04 | Thiếu L04 bằng 0 | 5 dòng/4 chứng từ ở U_A dù tổng tiền không đổi | Thất bại độ phủ |
| F05 | Inner join mapping bỏ L05 | A100/USD thành 1100/710/390 | Thất bại; không công bố variance -400 |
| F06 | Join plan vào dòng rồi SUM | Plan USD U_AB thành 9450 | Thất bại grain, sửa mô hình so plan |
| F07 | Lặp L01 thêm một bản | Trùng khóa; USD thành 3100 trước xử lý | Dừng so delta dòng đến khi xử lý trùng |
| F08 | L01 tăng 50, L02 giảm 50 | Net USD A100 vẫn 1400; hai delta, tổng trị tuyệt đối delta 100 | Thất bại giá trị theo khóa |
| F09 | Đổi mốc xem 10:20 sang 10:40, nguồn vẫn 09:50 | Tuổi 30 thành 50 phút | Mất cửa độ tươi, không sửa timestamp |
| F10 | Thiếu plan P03 | B200/USD phải giữ NO_PLAN và actual 700 | Không đổi thiếu plan thành 0 hoặc bỏ nhóm |
| F11 | Plan P03 bằng 0 | Giữ plan 0; achievement chưa xác định theo hợp đồng | Không chia cho 0 hoặc hiển thị 0% giả |
| F12 | Người dùng muốn xem plan theo kênh | Không có plan kênh trong đầu vào | Tách yêu cầu hoặc bổ sung quy tắc/phạm vi đã duyệt |

F03 là test chính sách phòng thủ trên hai phạm vi mô phỏng hoặc sandbox đã cấp, không phải hướng dẫn thử truy cập dữ liệu thật ngoài quyền. Nếu xuất hiện dữ liệu ngoài phạm vi ở một hệ thống thực, không tiếp tục mở rộng điều tra; chuyển đúng đầu mối với bằng chứng tối thiểu.

## Lỗi thường gặp và cách sửa

| Biểu hiện / cách làm sai | Nguyên nhân và hệ quả trong case | Cách sửa có bằng chứng |
|---|---|---|
| Chọn sản phẩm trước khi định nghĩa actual | Chưa chốt trạng thái/dấu nên có thể trộn DRAFT hoặc bỏ dòng đảo, làm sai bộ số chuẩn | Khóa hợp đồng POSTED/giữ dấu và đối chiếu bộ S1 trước chọn tính năng |
| Cho rằng kết nối được là nguồn được hỗ trợ | Kết nối kỹ thuật không xác nhận object/mode; delta, version hoặc policy vẫn có thể không phù hợp | Ghi đúng source/release/object/interface/feature và tài liệu tương ứng; giữ phần chưa rõ ở G2 |
| Gọi federation là “không có dữ liệu ra ngoài” | Chỉ xét chỗ lưu bảng mà quên kết quả truy vấn và audience tại nơi tiêu thụ | Duyệt toàn đường dữ liệu và bản sao theo chính sách, không chỉ chọn chế độ remote |
| Cho rằng replication tự giữ mọi lịch sử | Bảng cập nhật hiện trạng có thể ghi đè quá khứ, nên không tái lập số đã công bố | Tách trạng thái hiện tại với snapshot lịch sử, version và retention được phép |
| Để plan đi cùng grain chứng từ rồi SUM | Một plan công ty bị lặp trên nhiều actual; plan USD bị cộng thành 9450 thay 2150 | Gộp actual về grain so plan, kiểm plan duy nhất và so tập khóa nhóm hai chiều |
| Inner join để bỏ khách thiếu kênh | Không khớp C99 bị loại khỏi actual; A100/USD mất 300 và variance thành -400 | Làm giàu giữ khóa và ngoại lệ C99; kiểm A100/USD còn 1400 và nhóm chưa phân loại 300 |
| Dùng grand total để nghiệm thu | Tổng không đo độ phủ hoặc từng giá trị; mất dòng 0 hay delta bù nhau vẫn lọt | So tập khóa, số lần xuất hiện, giá trị và số kiểm soát; từ chối mất L04 hoặc abs delta 100 |
| Mặc định quyền SAP nguồn đi theo bản sao | Chưa có ánh xạ chính sách ở đích; sản phẩm có thể quá quyền hoặc thiếu quyền | Chốt chính sách độc lập, kiểm từng đường/danh tính đã được duyệt; không dùng tài khoản rộng hơn thay test |
| Lấy giờ refresh mới nhất làm mốc nguồn | Nhầm thời điểm thử với độ đầy đủ dữ liệu; 10:40 vẫn bị gọi là mới dù nguồn đã 50 phút | Ghi mốc nguồn được chấp nhận, lần thử lỗi và thời điểm quan sát riêng |
| Mở rộng PoC thành thay toàn bộ BW | Đổi mục tiêu giữa chừng làm mất kiểm soát scope và đánh giá lại logic đã nghiệm thu | Giữ sản phẩm DS-FIT-01 cụ thể; việc chuyển đổi là đề án riêng có quyết định riêng |
| Tạo nhiều space trước khi có owner | Ranh giới kỹ thuật không chỉ định ai nhận C99 hoặc lỗi nạp | Giao trách nhiệm dữ liệu và vận hành trước topology; ghi đầu mối và bằng chứng chấp nhận |
| Đổi currency label để có một tổng chung | Nhãn mới không tạo phép chuyển đổi; tổng tiền mất nghĩa và không đối chiếu được | Giữ USD/EUR riêng hoặc bổ sung hợp đồng tỷ giá/ngày/quy tắc chuyển đổi được duyệt |

## Bài thực hành

### Bài 1 — Đưa câu hỏi về đúng sản phẩm

Một quản lý muốn: “Dashboard actual/plan, nhập lại plan từng kênh, hủy hóa đơn sai và xem số đã chốt tháng trước”. Dựa vào DS-FIT-01, phân phần nào đã có dữ liệu/hợp đồng, phần nào cần thêm thiết kế và phần nào nằm ngoài sản phẩm báo cáo hiện tại. Không kết luận chỉ bằng tên một công cụ.

### Bài 2 — Tính bộ số cho U_A

Từ bảng actual, viết tập khóa U_A, số dòng, số chứng từ và actual/cost/margin theo currency. Tính actual/plan và giải thích vì sao không có một dòng total chung bằng USD cộng EUR.

### Bài 3 — Tổng khớp nhưng scope sai

Một bản kết quả U_A mất L04; mọi dòng khác đúng. Bản khác giữ đủ khóa nhưng L01 tăng 50 và L02 giảm 50. Mỗi bản qua được phép kiểm nào và thất bại phép kiểm nào? Ghi kết luận nghiệm thu, không tự quy nguyên nhân cho connector hoặc quyền.

### Bài 4 — Plan bị lặp

Người làm mô hình join plan theo công ty/currency vào từng dòng actual rồi tổng hợp. Tính plan USD của U_A, plan USD của U_AB và cách sửa giữ cả nhu cầu truy vết chứng từ lẫn so plan. Nếu người dùng muốn plan theo kênh, nêu thông tin thiếu.

### Bài 5 — Độ tươi và lịch sử

Lúc 10:40, màn hình ghi refresh attempt 10:38 nhưng bộ được chấp nhận vẫn là S1 đầy đủ tới 09:50. Tính tuổi nguồn và quyết định theo ngưỡng 45 phút. Nếu cần xem “số đã công bố tuần trước”, nói vì sao remote current hoặc bảng delta hiện tại chưa tự chứng minh đáp ứng.

### Bài 6 — Viết kết luận chọn hướng

Cho thêm hai dữ kiện: chủ nguồn chưa xác nhận đối tượng trích xuất, chính sách sao chép dữ liệu đã được duyệt cho các trường trong case. Viết kết luận tối đa năm câu, ghi hướng ưu tiên thử, cửa còn thiếu, ngoại lệ C99 và điều kiện dừng. Không điền runtime PASS.

### Tự đối chiếu bài tập

<details>
<summary>Lời giải và lập luận Bài 1–6</summary>

**Bài 1.** Actual/plan theo công ty–currency và actual theo kênh nằm trong DS-FIT-01. Nhập/duyệt plan kênh cần quy trình planning, quyền và grain kế hoạch mới; hiện chỉ có plan công ty. Hủy hóa đơn thuộc giao dịch nguồn và ngoài phạm vi sản phẩm này. Số đã chốt cần hợp đồng snapshot/lịch sử, version và retention, không mặc định từ bảng hiện tại. Có thể phối hợp các thành phần phù hợp, nhưng không biến tên Datasphere hoặc SAC thành bằng chứng cả bốn phần đã giải quyết.

**Bài 2.** U_A = L01–L06, 6 dòng/5 chứng từ. USD có 5 dòng/4 chứng từ, 1400/920/480; EUR một dòng/một chứng từ, 400/260/140. USD so 1500: delta -100, đạt 93.3333%; EUR so 450: delta -50, đạt 88.8889%. Hai loại tiền khác đơn vị; không có tỷ giá/ngày/quy tắc đổi tiền trong case để tạo một tổng tiền chung.

**Bài 3.** Mất L04 vẫn có USD 1400 và EUR 400, nhưng U_A còn 5 dòng/4 chứng từ và thiếu đúng một khóa. Bản đổi hai amount vẫn đủ khóa/số dòng/chứng từ và các tổng net không đổi, nhưng hai giá trị theo khóa sai +50/-50, abs delta 100 USD. Cả hai không đạt nghiệm thu dữ liệu chi tiết. Kết quả chỉ chỉ ra loại khác biệt, chưa chứng minh nguyên nhân triển khai.

**Bài 4.** U_A/USD có 5 × 1500 = 7500 plan sai. U_AB/USD thêm 3 × 650 = 1950 nên thành 9450; chuẩn là 2150. Gộp actual đúng grain so plan, kiểm cả hai tập khóa nhóm, giữ actual chi tiết ở sản phẩm riêng. Plan theo kênh thiếu dữ liệu hoặc quy tắc phân bổ đã được nghiệp vụ duyệt; không chia đều, lặp plan hoặc mặc định actual share là plan share.

**Bài 5.** Tuổi nguồn 10:40 − 09:50 = 50 phút, vượt 45 phút. Attempt 10:38 không làm nguồn tươi hơn và không thay thế lượt đã chấp nhận. Cần cảnh báo trạng thái và xử lý theo hợp đồng vận hành. Báo cáo số đã công bố quá khứ cần một bộ dữ liệu và version có thể tái lập; đọc hiện trạng hoặc cập nhật bảng hiện tại không tự giữ trạng thái trước đó.

**Bài 6.** Một kết luận hợp lệ: “DS-FIT-01 phù hợp có điều kiện để làm PoC lớp actual/plan, ưu tiên thử cơ chế nạp được nguồn hỗ trợ và lớp tiêu thụ bảo vệ theo danh tính. Chính sách sao chép đã duyệt không thay xác nhận object/interface, nên cửa nguồn còn mở và chưa triển khai đường đọc thật. Giữ L05/300 USD ở nhóm chưa phân loại; chưa nhận yêu cầu kênh đầy đủ. Chưa có runtime, tải hoặc độ tươi để ghi PASS. Dừng hướng đề xuất nếu không có đối tượng được hỗ trợ hoặc không thể chứng minh đúng khóa/quyền.”

</details>

## Câu hỏi tự kiểm tra

1. Một yêu cầu cần “dashboard nhanh hơn” có đủ lý do thêm Datasphere không?
2. Vì sao tên sản phẩm nguồn và việc đăng nhập được chưa đủ xác nhận một đường trích xuất?
3. Replication thành công có đồng nghĩa dữ liệu đủ mới và có lịch sử không?
4. Một space được đặt tên theo công ty có tự bảo vệ đúng các dòng khi chia sẻ hoặc tiêu thụ không?
5. Vì sao plan không được cộng như amount trên các dòng chứng từ?
6. Có được nhận phân tích theo kênh đầy đủ khi giữ đúng tổng nhưng còn C99 chưa mapping không?
7. Vì sao kết luận FIT_FOR_POC_WITH_CONDITIONS có giá trị hơn một chữ “Yes” thiếu bằng chứng?

<details>
<summary>Gợi ý trả lời tự kiểm tra</summary>

1. Chưa. Cần biết nút thắt dữ liệu, ngữ nghĩa, nguồn và tải. Nếu chỉ đổi cách trình bày trên một nguồn đã đạt, lớp dữ liệu mới chưa có lợi ích được chứng minh.
2. Tính năng hỗ trợ phụ thuộc source/release/object/interface/mode và các prerequisite; quyền truy cập còn phụ thuộc chính sách. Kết nối chỉ là một phần của bằng chứng.
3. Không. Thành công kỹ thuật cần kèm mốc nguồn/kiểm đủ và điều kiện chấp nhận; giữ trạng thái mới nhất khác giữ lịch sử.
4. Không. Phải thiết kế quyền chức năng, đối tượng, dòng và audience theo đường thực tế. Tên space không thay cơ chế hoặc test chính sách.
5. Plan có grain công ty/kỳ/currency/version; khi lặp vào fact detail, cùng một số bị cộng nhiều lần. Phải ghép và tính ở đúng grain.
6. Không cho yêu cầu mọi dòng có kênh. Có thể nhận một phạm vi hẹp hơn về actual/plan nếu nghiệp vụ chấp nhận ngoại lệ, nhưng phải ghi điều kiện đó cạnh kết luận.
7. Nó nêu mục đích, giả thuyết thử, phần đã tính, phần chưa biết, người xác minh và cửa dừng; người tiếp theo có thể tiến mà không nhầm một đề xuất thành phê duyệt sản xuất.

</details>

## Checklist nghiệm thu hồ sơ chọn phạm vi

- [ ] Câu hỏi actual/plan và phần ngoài phạm vi được ghi rõ; không gộp hủy chứng từ hoặc nhập/duyệt plan vào sản phẩm này.
- [ ] Hồ sơ nguồn ghi source/release/object/interface/mode, feature, policy và chủ xác nhận; tên SRC_SALES_V1 không bị coi là object SAP thật.
- [ ] Grain và khóa actual, plan, mapping và đầu ra được chốt trước join; plan duy nhất theo công ty/năm/kỳ/currency/version.
- [ ] Bộ S1/M1/BUD01, ERP_A/100, FY 2026/kỳ 011, POSTED và hai chính sách U_A/U_AB khớp hợp đồng.
- [ ] U_A có đúng L01–L06/6 dòng/5 chứng từ; U_AB đúng L01–L10/10 dòng/9 chứng từ, mỗi khóa một lần và không có C300.
- [ ] Actual/cost USD U_AB = 2100/1365; EUR = 600/390; giữ dấu âm, L04 bằng 0 và kiểm từng khóa khi kết luận mức chi tiết.
- [ ] Actual/plan/variance USD = 2100/2150/-50, EUR = 600/630/-30; achievement tính từ tổng cùng currency, không SUM hay AVG tỷ lệ.
- [ ] L05/300 USD còn trong actual và MISSING_CHANNEL; yêu cầu kênh đầy đủ chưa được gắn nhãn đạt khi ngoại lệ chưa được giải quyết.
- [ ] Ca thiếu plan giữ NO_PLAN và actual, plan 0 tách riêng với achievement chưa xác định; không nhân plan hoặc bỏ nhóm thiếu.
- [ ] Mốc nguồn và thời điểm xem có timezone; 10:20/10:40 cho tuổi 30/50 phút, lần thử lỗi không thay mốc được chấp nhận.
- [ ] Quyền chức năng/đối tượng/dòng và audience bản sao có người phụ trách; runtime chưa chạy vẫn ghi chưa xác minh, không dùng filter client thay bảo vệ.
- [ ] G1–G6 và phiếu DS-FIT-01 tách tính toán fixture khỏi tenant, tải/chi phí/độ tươi thực; có điều kiện dừng, đầu mối ngoại lệ và bằng chứng thử lại.

## 9. Kết luận cần mang sang thiết kế spaces

Một phạm vi Datasphere tốt không phải danh sách bảng cần nạp, cũng không phải lời khẳng định “cloud làm được”. Nó là hợp đồng nối câu hỏi kinh doanh với nguồn được hỗ trợ, ngữ nghĩa có thể kiểm chứng, quyền sở hữu, giới hạn truy cập và điều kiện vận hành.

Với DS-FIT-01, actual/plan công ty–currency và actual có truy vết là hướng có cơ sở để thử. Fixture chứng minh được số chuẩn và những thiết kế sai như lặp plan, bỏ dòng thiếu kênh hoặc bỏ dòng 0. Nó chưa chứng minh kết nối, DAC, độ tươi, tốc độ hoặc chi phí của một hệ thống thật.

Khi đi tiếp, phải mang theo bộ S1/M1/BUD01, ma trận U_A/U_AB, ngoại lệ C99, bảng grain và các cửa còn mở. Từ đó mới thiết kế spaces theo chủ sở hữu và ranh giới dữ liệu, không dùng cấu trúc folder hoặc topology để thay cho các quyết định chưa được giải đáp.

## Tài liệu tham khảo

Các nguồn dưới đây là SAP chính thức, dùng cho vị trí và khả năng sản phẩm. Fixture, ngưỡng thời gian, người dùng, công thức quản trị, ma trận và quyết định DS-FIT-01 là thiết kế học tập tự xây dựng. Tài liệu đã được đối chiếu theo nội dung trực tiếp của SAP Learning và chỉ mục chính thức cho những trang SAP Help không hiện phần nội dung tương tác; khi áp dụng phải tra lại đúng release, tenant và giao diện.

1. [SAP Learning — Describing SAP Datasphere](https://learning.sap.com/courses/exploring-sap-datasphere-1/describing-sap-datasphere_b2460800-7b02-4d79-b9b5-6394f0478066): vai trò tích hợp, ngữ nghĩa và kho dữ liệu.
2. [SAP Learning — Outlining the Architecture of SAP Business Data Cloud](https://learning.sap.com/courses/introducing-sap-business-data-cloud/outlining-the-architecture-of-sap-business-data-cloud_e0e3df7e-a215-4d80-8c8f-5f9689293dac): phân biệt nền tảng và các thành phần.
3. [SAP Help — What Is SAP Analytics Cloud?](https://help.sap.com/docs/SAP_ANALYTICS_CLOUD/00f68c2e08b941f081002fd3691d86a7/449cc17118304d73b2d50d562eff50a5.html): phạm vi BI và planning, không đồng nhất với lớp tích hợp.
4. [SAP BTP Integration Architecture Guide — SAP BW/4HANA for On-Premise and Hybrid Scenarios](https://help.sap.com/docs/sap-btp-guidance-framework/integration-architecture-guide/using-sap-bw-4hana): đặt lựa chọn tái sử dụng BW trong bối cảnh tích hợp.
5. [SAP Learning — Working with Connections](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-connections_d4d6a84e-e5a2-4bc7-aad9-f1c573319f91): loại cách cấp dữ liệu và connection theo space.
6. [SAP Help — Features Supported by Connections](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/505bf400544846148cf51e5b6d731a8b.html?locale=en-US): tra tính năng của đúng loại kết nối.
7. [SAP Help — SAP S/4HANA On-Premise Connections](https://help.sap.com/docs/SAP_DATASPHERE/c8a54ee704e94e15926551293243fd1d/a49a1e3cc50f4af89711d8306bdd8f26.html?locale=en-US&state=PRODUCTION&version=cloud): điều kiện theo nguồn và đường federation/replication.
8. [SAP Learning — Working with Remote Tables](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-remote-tables_ac21bb88-37b0-4035-b2b8-08105116544f): phân biệt remote access và replica.
9. [SAP Learning — Working with Replication Flows](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-replication-flows_f38ca7cf-56b7-43a0-a8ae-62da2e0613b2): các kiểu nạp và ranh giới cần kiểm theo nguồn.
10. [SAP Learning — Outlining Spaces](https://learning.sap.com/courses/exploring-sap-datasphere-1/outlining-spaces_d111e8ef-ddc6-4dd4-91ac-4bcbced48ba2): môi trường làm việc, tài nguyên và quyền theo phạm vi.
11. [SAP Learning — Working with Data Access Controls](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-data-access-controls_d25acd35-1aa9-483d-b287-6b8918cbe9d3): row-level security và đối tượng được bảo vệ.
12. [SAP Help — Applying Row-Level Security to Data Delivered through Intelligent Content](https://help.sap.com/docs/SAP_DATASPHERE/be5967d099974c69b77f4549425ca4c0/c83225fd195446f28c960671559c4a16.html?version=LATEST): phạm vi riêng của nội dung qua BDC và quyền tại đích.
13. [SAP Learning — Working with Analytic Models](https://learning.sap.com/courses/exploring-sap-datasphere-1/working-with-analytic-models_c7cf24f2-5b59-4fe4-b992-08dc0376f294): lớp phân tích đa chiều cho tiêu thụ.
