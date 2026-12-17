# Nghiệm thu lệnh bảo trì khi chi phí dịch vụ đến sau thời điểm hoàn tất kỹ thuật

## Mục tiêu và phạm vi

Một lệnh đã hoàn tất công việc ngoài hiện trường vẫn có thể còn chứng từ mua dịch vụ chưa được ghi nhận. Nếu đóng tài chính dựa vào số dư hiện tại mà không kiểm tra phần đang chờ, doanh nghiệp có thể bỏ sót chi phí hoặc phải xử lý lại trạng thái lệnh.

Bài này thuộc SAP Functional, chương Quản lý bảo trì SAP EAM/PM. Người học sẽ:

- Phân biệt bàn giao kỹ thuật, nghiệm thu dịch vụ mua ngoài và đóng nghiệp vụ lệnh.
- Truy chi phí dịch vụ đến muộn về đúng lệnh, chứng từ mua hàng và đối tượng nhận quyết toán.
- Đối chiếu vật tư xuất, vật tư trả, công nội bộ và dịch vụ mà không ghi nhận trùng.
- Lập bộ bằng chứng để quyết định giữ lệnh ở trạng thái chờ tài chính hay đủ điều kiện đóng.
- Giải thích vì sao số dư lệnh bằng không ở một thời điểm chưa chứng minh toàn bộ chi phí đã được thu thập.

Phạm vi thực hành là nhánh PM-22 của tình huống NM-06. Không đưa chi phí bảo trì này vào MO-06, các lệnh sản xuất khác hoặc bài tính giá thành đã chốt.

## 1. Ba quyết định cần tách riêng

### 1.1 Hoàn tất kỹ thuật

TECO, viết tắt của Technically Completed, thể hiện lệnh đã kết thúc về mặt kỹ thuật. SAP Learning mô tả một số nghiệp vụ tài chính và ghi nhận còn thiếu vẫn có thể tiếp tục sau TECO; trạng thái này không tương đương đóng mọi giao dịch. Khi triển khai, cần kiểm tra thêm user status, quyền và quy trình của hệ thống đang dùng. [SAP Learning: Completing Notifications and Orders](https://learning.sap.com/courses/exploring-business-processes-in-sap-s-4hana-asset-management/completing-notifications-and-orders_c6be4198-202f-4b3d-bba7-e2069b460e70)

Trong bài, người phụ trách kỹ thuật phải trả lời: công việc đã thực hiện đạt yêu cầu chưa, còn khuyết điểm phải xử lý không, và bằng chứng bàn giao nằm ở đâu? Một khoản tiền chưa hiện trong báo cáo chưa đủ để kết luận công việc chưa hoàn tất.

### 1.2 Nghiệm thu dịch vụ mua ngoài

Service Entry Sheet, viết tắt SES, ghi nhận dịch vụ thực hiện theo đơn mua hàng. Với luồng lean services được SAP minh họa, chỉ lưu SES chưa tạo tác động kế toán; bước phê duyệt dẫn đến chứng từ nhận hàng và cập nhật tài chính. Không lấy trạng thái bản nháp làm bằng chứng chi phí đã ghi sổ. [SAP Learning: Processing a Service Entry Sheet](https://learning.sap.com/courses/business-processes-in-sap-s-4hana-sourcing-and-procurement/processing-a-service-entry-sheet_e42ab0b6-291a-4dad-9f5c-7f508d21ae5c)

Cần phân biệt ba câu hỏi:

1. Nhà cung cấp đã làm công việc gì?
2. Ai được quyền xác nhận khối lượng và chất lượng đó?
3. Chứng từ nào thực sự tạo chi phí trên PM-22?

Nếu chỉ có biên bản của nhà cung cấp mà chưa có chấp nhận hợp lệ trong luồng mua hàng, hồ sơ chưa khép kín.

### 1.3 Đóng nghiệp vụ lệnh

Business completion là bước kết thúc tài chính của lệnh. Tài liệu SAP nêu các điều kiện như đã quyết toán, số dư bằng không và không còn đơn mua hàng mở tạo cam kết. Sau bước này, lệnh bị chặn nhận thêm bút toán. Việc hoàn tất lệnh cũng không đồng nghĩa công nợ nhà cung cấp đã được thanh toán. [SAP Help: Business Completion of an Order](https://help.sap.com/doc/b183ce53118d4308e10000000a174cb4/700_SFIN3E%20006/en-US/c3c9b65334e6b54ce10000000a174cb4.html)

Thiết kế kiểm soát của bài yêu cầu người duyệt có cả bằng chứng về phần đã ghi nhận lẫn xác nhận về phần còn chờ. Không dùng riêng một ảnh chụp số dư để ký đóng.

| Quyết định | Chủ thể kiểm tra chính trong bài | Bằng chứng cần có |
|---|---|---|
| Công việc kỹ thuật đạt | Giám sát bảo trì, đơn vị nhận bàn giao | Kết quả công việc, kiểm tra, khuyết điểm và quyết định xử lý |
| Dịch vụ được chấp nhận | Người có thẩm quyền nghiệm thu dịch vụ | PO/dòng PO, SES, phê duyệt và chứng từ phát sinh |
| Lệnh đủ điều kiện đóng nghiệp vụ | Người kiểm soát chi phí phối hợp mua hàng | Đối chiếu nguồn chi phí, hồ sơ mua hàng và kết quả quyết toán |
| Nhà cung cấp được thanh toán | Bộ phận công nợ theo quy trình thanh toán | Hóa đơn, tình trạng công nợ và điều kiện thanh toán |

Bảng trên là phân công kiểm soát cho bài tập, không phải bộ tên business role bắt buộc cho mọi hệ thống SAP.

## 2. Dữ kiện thực hành PM-22

Dữ liệu giả lập tại nhà máy NM01, tháng 06/2026, giờ Việt Nam; tất cả giá trị tiền là đồng và bỏ qua thuế.

### 2.1 Thiết bị và công việc

- Thiết bị EQ-01 tại vị trí FL-01 có mốc bảo dưỡng 2.000 giờ.
- Số đo trước là 1.995 giờ. Số đo 2.001 giờ được đo lúc 16:00 ngày 21/06 nhưng nhập bù lúc 08:00 ngày 22/06.
- Lượt kiểm tra cuối ngày 21/06 chỉ thấy 1.995 giờ; lượt kiểm tra 08:15 ngày 22/06 mới thấy đã đến hạn.
- Khoảng dừng được duyệt ngày 22/06 là 12:00–13:00.
- Thông báo BT-22 dẫn đến lệnh PM-22.

Các mốc đo, nhập dữ liệu và kiểm tra điều kiện gọi lệnh giải thích vì sao hồ sơ có nhiều thời điểm khác nhau. Không sửa giờ đo thành giờ nhập để làm dòng thời gian trông liền mạch.

Khoảng 12:00–13:00 là lịch dừng đã duyệt. Đề không cho giờ dừng thực tế; không tự ghi đó là downtime thực tế khi lập hồ sơ nghiệm thu.

### 2.2 Các nguồn chi phí

| Nguồn | Dữ kiện gốc cần giữ |
|---|---|
| Phụ tùng | Đặt trước và xuất 2 chiếc, 150.000 đồng/chiếc; sau đó trả 1 chiếc |
| Công nội bộ | 1,5 giờ, đơn giá 200.000 đồng/giờ |
| Phần chuẩn bị | Trong 1,5 giờ công có 30 phút chuẩn bị ngoài khoảng dừng máy |
| Dịch vụ mua ngoài | 250.000 đồng, được xác nhận sau hoàn tất kỹ thuật và trước đóng nghiệp vụ |
| Đối tượng nhận quyết toán | CC-01 |
| Quy tắc chống trùng | Nếu chi phí đã ghi khi nghiệm thu thì hóa đơn khớp không được làm tăng chi phí lần nữa |

Đề không cấp mã PO, mã SES, số hóa đơn, loại dịch vụ hay thời điểm ghi sổ chi tiết. Khi thực hành trên bản sao, dùng mã chứng từ hệ thống tạo và lưu vào bảng theo dõi; không coi mã tự đặt trong ghi chú là chứng từ thật.

Để diễn giải luồng tài chính, bài minh họa trường hợp mua dịch vụ có PO và nghiệm thu có định giá. Nếu hệ thống đào tạo dùng luồng khác, người học phải chỉ rõ sự kiện tạo chi phí tương ứng, không áp dụng máy móc tên ứng dụng hoặc bút toán minh họa.

### 2.3 Giới hạn suy luận

“Được xác nhận sau hoàn tất kỹ thuật” nói về thời điểm ghi nhận/chấp nhận dịch vụ trong tình huống. Nó chưa cho biết giờ nhà cung cấp thực hiện công việc ngoài hiện trường.

Người học phải kiểm tra bằng chứng thực hiện thay vì kết luận rằng nhà cung cấp bắt đầu làm việc sau TECO. Nếu thực tế vẫn còn công việc kỹ thuật chưa làm, đó là vấn đề tính hợp lệ của bàn giao; không thể giải quyết bằng cách chỉ nhập nốt một khoản chi phí.

## 3. Lập hồ sơ hai trục thời gian

Dùng hai trục độc lập để tránh đánh đồng “đến muộn” với “thực hiện muộn”.

| Trục | Các mốc phải phân biệt | Cách sử dụng |
|---|---|---|
| Thực hiện và chấp nhận kỹ thuật | Thực hiện công việc, kiểm tra kết quả, bàn giao | Xác định cơ sở kết luận đã hoàn tất công việc |
| Chứng từ và kế toán | Tạo/chấp nhận SES, ghi sổ chi phí, nhận hóa đơn, quyết toán, đóng nghiệp vụ | Xác định nguồn tiền và phần hồ sơ còn chờ |

Ngày thực hiện dịch vụ, ngày chứng từ, ngày ghi sổ và giờ tạo bản ghi có thể là các trường khác nhau. Không thay ngày ghi sổ chỉ để đặt mọi chứng từ trước TECO. Nếu kỳ ghi sổ đã khóa, chuyển cho bộ phận có thẩm quyền xử lý theo chính sách kỳ kế toán.

Sơ đồ dưới đây mô tả quan hệ cần kiểm tra, không ấn định giờ phát sinh ngoài dữ kiện đề bài.

```mermaid
flowchart TD
    A[BT-22: nhu cầu bảo trì EQ-01] --> B[PM-22: thực hiện và lưu bằng chứng]
    B --> C[Đánh giá bàn giao kỹ thuật]
    C --> D[Hoàn tất kỹ thuật]
    D --> E[Chấp nhận dịch vụ đến muộn]
    E --> F[Đối chiếu chi phí và hóa đơn]
    F --> G[Quyết toán về CC-01]
    G --> H{Hết phần chờ và hồ sơ khớp?}
    H -- Chưa --> I[Giữ hồ sơ mở về tài chính, phân công xử lý]
    I --> F
    H -- Rồi --> J[Đóng nghiệp vụ theo quyền và quy trình]
```

Nếu việc ghi nhận dịch vụ bị trạng thái hệ thống chặn, dừng ở bước đó, lưu thông báo và xác định nguyên nhân. Sơ đồ không phải chỉ thị bỏ qua kiểm soát hoặc mặc định hủy TECO.

## 4. Trình tự kiểm chứng trên hệ thống đào tạo

### Bước 1: Xác nhận đúng lệnh và đúng phạm vi

Mở PM-22 ở chế độ xem. Kiểm tra EQ-01, FL-01, thông báo BT-22 và dữ liệu tổ chức áp dụng cho lệnh.

Ghi lại:

- Trạng thái kỹ thuật và trạng thái người dùng đang có.
- Người, thời điểm và tham chiếu bàn giao kỹ thuật.
- Danh sách chứng từ vật tư, công và dịch vụ liên quan.
- Đối tượng nhận của quy tắc quyết toán, gồm tỷ lệ và hiệu lực.
- Các thông báo lỗi hoặc phần chờ được ghi nhận trong hồ sơ.

Không dựa vào việc thiết bị hiện thuộc một cost center nào để thay thế việc kiểm tra quy tắc trên chính PM-22. Trong đề, đích cần đối chiếu là CC-01.

### Bước 2: Đối chiếu vật tư và công trước khi nhìn tổng tiền

Truy từ dòng phụ tùng của PM-22 đến phiếu xuất hai chiếc và phiếu trả một chiếc. Kiểm tra đơn vị, đơn giá, tham chiếu lệnh, trạng thái đảo và dấu tiền.

Với công nội bộ, truy xác nhận về công đoạn và lượng công 1,5 giờ. Kiểm tra bản ghi thay thế hoặc hủy nếu có; không đếm cả xác nhận gốc lẫn bản đã đảo.

Ba mươi phút chuẩn bị nằm trong 1,5 giờ công. Không nhập thêm một khoản công chuẩn bị bên ngoài tổng đó. Cũng không ép 1,5 giờ công bằng một giờ dừng máy; lượng lao động và thời gian thiết bị ngừng là hai thước đo khác nhau.

Đầu ra bước này là danh sách nguồn hợp lệ, không chỉ một con số tổng.

### Bước 3: Kiểm tra khoản dịch vụ đang chờ

Từ hồ sơ mua hàng, xác định đúng PO và dòng PO phục vụ PM-22. Đối chiếu:

| Điểm kiểm tra | Câu hỏi cần trả lời |
|---|---|
| Đối tượng chịu chi phí | Dòng dịch vụ có quy về PM-22 theo luồng được dùng không? |
| Phạm vi dịch vụ | Nội dung được nghiệm thu có nằm trong công việc đã đặt và được phê duyệt không? |
| Khối lượng và giá trị | Bằng chứng nào giải thích khoản 250.000 đồng? |
| Thời điểm | Dịch vụ thực hiện khi nào, được xác nhận khi nào, ghi sổ kỳ nào? |
| Phê duyệt | Người chấp nhận có thẩm quyền và trạng thái phê duyệt cuối cùng là gì? |
| Chống trùng | Đã có SES hoặc chứng từ khác cho cùng phạm vi dịch vụ chưa? |
| Tình trạng mua hàng | Còn phần chưa nhận, chờ hóa đơn, tranh chấp hoặc cam kết nào không? |

Một SES đã lưu nhưng chưa được chấp nhận phải nằm trong danh sách chờ. Một SES đã chấp nhận nhưng chứng từ phát sinh bị đảo cũng chưa chứng minh chi phí đang tồn tại trên lệnh.

SAP mô tả actual cost của lean services được ghi tại bước chấp nhận SES; các điều chỉnh phù hợp có thể cập nhật khi nhận hóa đơn. Đây là cơ sở để chọn đúng sự kiện ghi chi phí, thay vì cộng mọi chứng từ có cùng giá trị. [SAP Help: Costs in Maintenance Orders](https://help.sap.com/docs/SAP_S4HANA_CLOUD/2dfa044a255f49e89a3050daf3c61c11/c2a6395540104fa29db5295cfbd1e17c.html)

### Bước 4: Ghi nhận phần dịch vụ hợp lệ theo quyền

Chỉ trên bản sao đào tạo được cấp quyền, hoàn thành luồng chấp nhận dịch vụ đã xác minh. Không đổi hạch toán sang CC-01 trực tiếp để tránh một lỗi trên PM-22; cách đó có thể làm sai đường đi chi phí mà bài yêu cầu kiểm tra.

Sau ghi nhận:

1. Lưu số SES và trạng thái được chấp nhận.
2. Lưu số chứng từ phát sinh và ngày ghi sổ.
3. Đọc lại dòng chi phí dịch vụ trên PM-22.
4. Đối chiếu giá trị tăng thêm với chính chứng từ vừa chấp nhận.
5. Kiểm tra không có dòng chi phí thứ hai cho cùng dịch vụ.

Nếu hệ thống từ chối vì user status, kỳ kế toán, thiếu quyền hay điều kiện mua hàng, ghi rõ thông báo và chủ sở hữu xử lý. Không lặp thao tác tạo mới nhiều lần, không mở khóa toàn bộ lệnh chỉ để “thử cho chạy”.

### Bước 5: Khớp hóa đơn mà không ghi chi phí lần thứ hai

Đối chiếu hóa đơn với đúng chứng từ mua hàng/nghiệm thu đã tạo chi phí. Trong nhánh chuẩn của bài, hóa đơn khớp khoản 250.000 đồng và không có thuế.

Sơ đồ giá trị giản lược cho trường hợp nghiệm thu có định giá:

```text
Khi chấp nhận dịch vụ:
  Ghi nhận chi phí dịch vụ trên PM-22       250.000
  Đối ứng tài khoản chờ hóa đơn             250.000

Khi hóa đơn khớp được ghi nhận:
  Xử lý khoản chờ hóa đơn                   250.000
  Ghi nhận phải trả nhà cung cấp            250.000

Chi phí dịch vụ phát sinh thêm do hóa đơn khớp: 0
```

Đây là mô hình giải thích luồng giá trị, không phải tên tài khoản G/L hay chứng từ định khoản bắt buộc cho mọi cấu hình. Với chênh lệch giá, thuế hoặc luồng nghiệm thu không định giá, phải phân tích riêng. Không tự đưa các tình huống đó vào đáp án PM-22.

Kiểm soát chống trùng của bài phải phát hiện việc nhập lại cùng hóa đơn hoặc tạo thêm dịch vụ cùng phạm vi. Không khẳng định mọi cấu hình SAP đều tự chặn tất cả hình thức trùng.

### Bước 6: Đối chiếu và quyết toán

Lập bảng nguồn chi phí trước khi chuyển sang đối tượng nhận. Sau đó kiểm tra quy tắc quyết toán của PM-22 về CC-01, chạy thử nếu chức năng hỗ trợ, rồi thực hiện trong phạm vi đào tạo được phép.

SAP Learning mô tả quyết toán là chuyển chi phí về đối tượng nhận; sau khi có actual cost bổ sung, có thể thực hiện quyết toán tiếp. Vì vậy cần phân biệt số tiền đã chuyển từng lần với số phát sinh lũy kế của lệnh. [SAP Learning: Settlement](https://learning.sap.com/courses/customizing-in-sap-s-4hana-asset-management/settlement_c40717b8-4eb7-4b1d-a659-e1512361b1ca)

Với bài này, kết quả cần chứng minh bằng hai phía: PM-22 được giải phóng số dư tương ứng và CC-01 nhận đúng tiền. Nhật ký chạy thành công nhưng sai đối tượng nhận vẫn là lỗi nghiệp vụ.

### Bước 7: Quyết định đóng hay giữ chờ

Chỉ đề nghị đóng khi bảng kiểm đã giải thích được toàn bộ nguồn và phần chờ. Mỗi mục chưa đạt cần có người xử lý, chứng từ liên quan và điều kiện kiểm tra lại.

Không đóng một PO còn nghĩa vụ thực tế bằng cách đánh dấu hoàn thành tùy tiện. Nếu đã nhận đủ nhưng còn sai sót lịch sử hoặc chứng từ treo, xử lý đúng nguyên nhân trước.

## 5. Bài thực hành: lập hồ sơ nghiệm thu PM-22

### 5.1 Đề bài

Dùng dữ kiện ở mục 2, không cộng thêm thuế, chi phí sản xuất hay một lần công chuẩn bị thứ hai.

Lập hồ sơ trả lời các yêu cầu sau:

1. Tính giá trị vật tư xuất, vật tư trả, vật tư sử dụng ròng và công nội bộ.
2. Xác định chi phí đã có nếu vật tư cùng công đã ghi đủ nhưng khoản dịch vụ chưa được chấp nhận.
3. Xác định tổng chi phí sau khi khoản dịch vụ hợp lệ được ghi nhận.
4. Giải thích tác động của hóa đơn khớp nếu chi phí dịch vụ đã ghi khi nghiệm thu.
5. Tính số dư PM-22 trước và sau quyết toán, với giả định chưa có lần quyết toán nào trước đó.
6. Tính phần cần quyết toán bổ sung nếu vật tư cùng công đã được quyết toán trước khi dịch vụ đến.
7. Nêu vì sao lệnh từng có số dư bằng không vẫn có thể chưa đủ điều kiện đóng nghiệp vụ.
8. Đưa ra kết luận về thời điểm nghiệm thu dịch vụ so với TECO mà không bịa ngày hoặc giờ.
9. Chỉ ra bằng chứng cần bổ sung để kết luận downtime thực tế và thời điểm nhà cung cấp thực hiện công việc.
10. Viết quyết định nghiệm thu tài chính có điều kiện, kèm các chứng từ còn chờ nếu chưa đủ hồ sơ.

### 5.2 Mẫu bảng người học tự điền

| Nguồn | Chứng từ gốc | Giá trị ghi tăng | Giá trị giảm/đảo | Giá trị ròng còn hiệu lực |
|---|---|---:|---:|---:|
| Phụ tùng | Phiếu xuất và phiếu trả của PM-22 | … | … | … |
| Công nội bộ | Xác nhận công hợp lệ | … | … | … |
| Dịch vụ | SES và chứng từ tạo chi phí | … | … | … |
| Hóa đơn khớp | Hóa đơn tham chiếu khoản dịch vụ | Tách phần chi phí tăng thêm khỏi phải trả | … | … |

Đừng điền một số hóa đơn tưởng tượng. Ghi “chưa có dữ liệu” khi chưa thu thập được chứng từ, kèm hành động cần làm.

### 5.3 Bộ bằng chứng phải nộp

- Bảng liên kết BT-22 → PM-22 → EQ-01/FL-01.
- Bằng chứng vật tư xuất hai, trả một, cùng lượng ròng và dấu tiền.
- Xác nhận 1,5 giờ công, có giải thích 30 phút chuẩn bị.
- PO/dòng PO, SES, phê duyệt và chứng từ tạo chi phí dịch vụ.
- Bằng chứng hóa đơn khớp và kiểm tra không tạo chi phí trùng.
- Quy tắc quyết toán, nhật ký thực hiện và dòng nhận tại CC-01.
- Bảng trạng thái và quyết định cuối, ghi rõ các giới hạn dữ liệu.

Nếu không có hệ thống đào tạo, có thể làm bảng tính tay và mô tả bằng chứng cần tìm. Phải ghi rõ đây là lời giải trên dữ kiện, không phải bằng chứng đã thực hiện giao dịch SAP.

## 6. Tự đối chiếu kết quả

Chỉ đọc phần này sau khi hoàn thành bảng ở mục 5.

### 6.1 Đối chiếu lượng và tiền

| Khoản | Phép tính | Giá trị |
|---|---|---:|
| Xuất phụ tùng | 2 × 150.000 | 300.000 |
| Trả phụ tùng | 1 × 150.000 | Giảm 150.000 |
| Vật tư ròng | 300.000 − 150.000 | 150.000 |
| Công nội bộ | 1,5 × 200.000 | 300.000 |
| Vật tư và công | 150.000 + 300.000 | 450.000 |
| Dịch vụ được chấp nhận | Theo dữ kiện đề | 250.000 |
| Tổng chi phí PM-22 | 450.000 + 250.000 | **700.000** |

Có thể kiểm tra chéo theo dấu của các nguồn:

```text
Tổng ghi tăng nguồn chi phí:   300.000 + 300.000 + 250.000 = 850.000
Giảm do trả một phụ tùng:                                150.000
Chi phí ròng cần giải thích:  850.000 - 150.000          = 700.000
```

850.000 không phải tổng cần quyết toán. Đó là tổng trước khi tính phiếu trả.

Số lượng phụ tùng sử dụng ròng là một chiếc. Tổng giờ công vẫn là 1,5 giờ; không cộng 0,5 giờ chuẩn bị thêm lần nữa. Không tính chi phí công theo một giờ dừng đã duyệt rồi bỏ mất phần chuẩn bị.

### 6.2 Chưa quyết toán trước khi dịch vụ đến

Giả định vật tư, công và dịch vụ đều đã ghi đủ, chưa có lần quyết toán nào và không có khoản khác trên lệnh:

| Mốc | Chi phí nguồn ròng lũy kế | Đã quyết toán lũy kế | Số dư PM-22 |
|---|---:|---:|---:|
| Sau vật tư và công | 450.000 | 0 | 450.000 |
| Sau chấp nhận dịch vụ | 700.000 | 0 | 700.000 |
| Sau quyết toán đủ về CC-01 | 700.000 | 700.000 | 0 |

CC-01 nhận 700.000 đồng. Tổng chi phí nghiệp vụ bảo trì vẫn là 700.000 đồng; không cộng 700.000 trên phân tích nguồn của lệnh với 700.000 đã chuyển đến CC-01 để thành 1.400.000.

Sau quyết toán, một báo cáo bao gồm cả dòng chuyển đi có thể cho số dư lệnh bằng không. Khi chứng minh nguồn 700.000, phải tách dòng chi phí gốc với dòng quyết toán, không đọc nhầm số dư bằng không là “không phát sinh chi phí”.

### 6.3 Đã quyết toán vật tư và công trước đó

Đây là nhánh kiểm tra độc lập của bài. Khôi phục cùng dữ kiện gốc; không cộng số liệu nhánh này với nhánh 6.2.

| Mốc | Chi phí nguồn ròng lũy kế | Đã quyết toán lũy kế | Số dư PM-22 |
|---|---:|---:|---:|
| Vật tư và công đã ghi | 450.000 | 0 | 450.000 |
| Quyết toán lần đầu | 450.000 | 450.000 | 0 |
| Dịch vụ đến và được chấp nhận | 700.000 | 450.000 | 250.000 |
| Quyết toán phần bổ sung | 700.000 | 700.000 | 0 |

Lần bổ sung chỉ xử lý phần chưa chuyển là 250.000 đồng theo kết quả hệ thống. Không tự tạo bút toán chuyển thêm toàn bộ 700.000 đồng sau lần đầu 450.000.

Số dư bằng không ở dòng thứ hai chỉ chứng minh phần đã ghi lúc đó đã được chuyển hết. Khoản dịch vụ đang chờ vẫn làm hồ sơ chưa đủ để ký kết thúc tài chính.

### 6.4 Tác động của hóa đơn khớp

Vì chi phí dịch vụ 250.000 đã được ghi khi nghiệm thu theo giả định bài:

- Hóa đơn khớp không làm chi phí PM-22 tăng thêm 250.000.
- Nếu hóa đơn đến trước quyết toán, tổng nguồn vẫn là 700.000.
- Nếu hóa đơn đến sau khi đã chuyển đủ chi phí và không tạo chênh lệch chi phí, không có thêm 250.000 cần quyết toán chỉ vì xuất hiện hóa đơn.
- Công nợ phải trả và tình trạng thanh toán phải được kiểm tra riêng.

Nếu bảng cho 950.000 đồng, cần truy ngay việc ghi hai lần khoản dịch vụ. Không sửa tổng bằng một khoản giảm không có chứng từ để ép về đáp án.

### 6.5 Kết luận về thời gian

Quan hệ đã cho là:

```text
Hoàn tất kỹ thuật PM-22
    < Xác nhận khoản dịch vụ 250.000
    < Đóng nghiệp vụ PM-22
```

Không có dữ kiện để gắn ngày giờ cụ thể cho ba mốc trên, cũng chưa có số downtime thực tế. Hồ sơ tốt giữ nguyên phần chưa biết và chỉ rõ bằng chứng cần lấy, thay vì bịa thời điểm để hoàn chỉnh biểu mẫu.

## 7. Ma trận kiểm thử nghiệm thu

Các ca dưới đây là tiêu chí kiểm soát do bài thiết kế. Chạy từng ca trên bản sao độc lập hoặc khôi phục trạng thái trước mỗi ca. “Không đạt” nghĩa là hồ sơ chưa được chấp nhận, không mặc định hệ thống luôn tự phát hiện.

| Ca | Dữ liệu hoặc tình trạng cần kiểm tra | Kết quả mong đợi |
|---|---|---|
| Chuẩn | Xuất 2, trả 1, công 1,5 giờ, dịch vụ 250.000 được chấp nhận | Giải thích đủ 700.000, chuyển đúng CC-01 và số dư cuối bằng 0 |
| Thiếu phiếu trả | Chỉ thấy xuất hai chiếc | Không chấp nhận tổng; truy phiếu trả trước khi ký |
| Công bị tính thừa | Có thêm 0,5 giờ chuẩn bị ngoài 1,5 giờ đã ghi | Phát hiện trùng; xử lý xác nhận theo chứng từ, không giảm tiền tùy ý |
| SES còn nháp | Có chứng từ dịch vụ nhưng chưa chấp nhận | Ghi phần chờ, không coi tiền đã ghi đủ |
| Sai account assignment | Dịch vụ cùng giá trị nhưng thuộc lệnh khác | Từ chối dùng làm bằng chứng PM-22 |
| Lặp dịch vụ | Hai chứng từ cùng bao phủ một phạm vi thực hiện | Kiểm tra trùng, chỉ giữ phần hợp lệ có căn cứ |
| Hóa đơn khớp | Khoản dịch vụ đã ghi chi phí và hóa đơn đúng 250.000 | Phần chi phí tăng thêm do hóa đơn bằng 0 |
| Số dư 0 nhưng còn phần chờ | Đã chuyển 450.000, dịch vụ chưa nhận | Chưa kết luận đủ điều kiện đóng |
| Sai receiver | Lệnh hết số dư nhưng tiền không về CC-01 | Không đạt nghiệm thu quyết toán |
| Chứng từ đã đảo | Báo cáo liệt kê SES nhưng nguồn chi phí đã bị đảo | Kiểm tra hiệu lực thực tế, không dùng chứng từ đã vô hiệu |
| Nhầm thời gian | Ghi 12:00–13:00 là downtime thực tế chỉ từ lịch duyệt | Yêu cầu bằng chứng thực tế, không điền khẳng định |
| Bị trạng thái chặn | Ghi nhận dịch vụ muộn bị từ chối | Lưu log, phân loại nguyên nhân và giao người có quyền xử lý |

Mỗi kết quả phải dẫn tới chứng từ hoặc kiểm tra có thể lặp lại. Một ảnh màn hình chỉ có tổng tiền không đủ phân biệt ca chuẩn với ca sai receiver hoặc ca ghi trùng rồi bù trừ.

## 8. Bảng kiểm trước khi ký đóng

### 8.1 Kỹ thuật và truy nguyên

- [ ] BT-22, PM-22, EQ-01 và FL-01 liên kết đúng.
- [ ] Kết quả bảo trì và bằng chứng bàn giao đã được kiểm tra.
- [ ] Không dùng thời điểm nhập số đo thay cho thời điểm đo.
- [ ] Không suy downtime thực tế từ khoảng dừng đã duyệt.
- [ ] Mọi khuyết điểm hoặc công việc còn lại có quyết định xử lý rõ.

### 8.2 Chi phí và chứng từ mua hàng

- [ ] Xuất và trả phụ tùng được đối chiếu, vật tư ròng 150.000.
- [ ] Công hợp lệ là 300.000, đã bao gồm chuẩn bị.
- [ ] Dịch vụ 250.000 có chứng từ chấp nhận và nguồn chi phí phù hợp.
- [ ] Hóa đơn khớp không ghi tăng chi phí lần hai.
- [ ] Phần chưa nhận, chờ hóa đơn, đảo chứng từ hoặc tranh chấp được rà soát.
- [ ] Không có PO mở tạo nghĩa vụ bị bỏ qua chỉ vì báo cáo lệnh có số dư thấp.

### 8.3 Quyết toán và kết luận

- [ ] Chi phí nguồn ròng giải thích đủ 700.000.
- [ ] CC-01 nhận lũy kế 700.000, không cộng trùng giữa các lần.
- [ ] Số dư PM-22 bằng không sau phần quyết toán cần thiết.
- [ ] Trạng thái, log kiểm tra và giới hạn dữ liệu được lưu cùng hồ sơ.
- [ ] Người có thẩm quyền xác nhận không còn khoản chi phí dự kiến cần xử lý trên lệnh.

Nếu còn một mục chưa đạt, ghi “chờ xử lý” cùng chứng từ và người phụ trách. Đừng đổi toàn bộ bảng kiểm sang đạt chỉ vì hệ thống cho phép lưu trạng thái.

## 9. Mẫu kết luận nghiệm thu

Mẫu sau là kết luận kỳ vọng trên dữ kiện đã đối chiếu, không phải xác nhận rằng giao dịch thực đã được thực hiện:

> Hồ sơ PM-22 của EQ-01 tại FL-01 đã giải thích vật tư ròng 150.000 đồng, công nội bộ 300.000 đồng và dịch vụ 250.000 đồng. Khoản dịch vụ được xác nhận sau hoàn tất kỹ thuật, trước đóng nghiệp vụ. Hóa đơn khớp không làm tăng chi phí dịch vụ lần thứ hai. Tổng nguồn chi phí là 700.000 đồng, đối chiếu với số nhận lũy kế tại CC-01 và số dư cuối PM-22 bằng không. Chỉ đề nghị đóng nghiệp vụ sau khi chứng từ mua hàng, phần chờ và các bằng chứng bàn giao đã được xác nhận đầy đủ. Hồ sơ chưa cung cấp downtime thực tế; không sử dụng lịch dừng đã duyệt thay cho số liệu đó.

Khi làm bài trên hệ thống, thay phần mô tả bằng số chứng từ thực tế và kết quả kiểm tra. Nếu còn thiếu SES được chấp nhận hoặc chưa chứng minh phần mua hàng đã hoàn tất, sửa kết luận thành “chưa đủ điều kiện nghiệm thu tài chính”, nêu chính xác phần thiếu.

## 10. Ghi nhớ

Mục tiêu của nghiệm thu không phải làm cho mọi báo cáo có số dư đẹp. Người phụ trách SAP Functional cần chứng minh một chuỗi nhất quán: đúng công việc, đúng nguồn chi phí, đúng thời điểm chứng từ, đúng đối tượng nhận và không bỏ phần chờ.

Với PM-22, điểm kiểm tra then chốt là bảo toàn khoản dịch vụ đến muộn trong luồng hồ sơ mà không biến nó thành công việc kỹ thuật mới, không ghi hai lần khi nhận hóa đơn và không cộng sang giá thành lệnh sản xuất.
