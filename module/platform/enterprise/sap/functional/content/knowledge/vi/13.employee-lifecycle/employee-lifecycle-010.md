# Thực hành truy từ hồ sơ nhân viên đến kết quả lương, cost center và chứng từ ghi sổ FI hoặc CO

## 1. Mục tiêu của bài thực hành

Một nhân viên đã chuyển sang đơn vị B nhưng vẫn có chi phí bổ sung về đơn vị A. Điều này có thể đúng nếu khoản bổ sung thuộc ngày làm việc trước điều chuyển. Ngược lại, tổng chi phí công ty đúng chưa chứng minh chi phí của từng đơn vị đúng. Muốn kết luận, người làm SAP Functional phải lần từ hồ sơ có hiệu lực đến dữ liệu công, kết quả lương, quy tắc hạch toán và chứng từ thực tế.

Bài thuộc chương **Vòng đời nhân sự**, tập trung thực hành truy vết và đối chiếu giữa HR, payroll, FI và CO. Sau bài, người học cần:

- Chọn đúng nhân viên, quan hệ việc làm và kết quả lương của kỳ/lần xử lý cần kiểm.
- Xác định cost center theo nguồn, thời điểm và các quy tắc phân bổ có liên quan.
- Nối kết quả lương với posting run, chứng từ tổng hợp và chứng từ kế toán.
- Giải thích chi phí, lương phải trả, tạm ứng và tiền chi bằng các cầu nối riêng.
- Phân biệt ngày làm việc gốc, kỳ xử lý lương, ngày ghi sổ và ngày thanh toán.
- Truy ngược có kiểm soát từ FI/CO về nguồn mà không mở quyền lương cá nhân cho người không có nhiệm vụ.

Ca chính là **HR-07 · Điều chuyển giữa kỳ và trả bổ sung tiền làm thêm**, mã ngữ cảnh **nhan-su-tien-luong**. Công ty NS01, giờ Việt Nam và tiền VND. Mức tiền, lịch và cách hạch toán đều là giả lập; bỏ qua thuế, bảo hiểm và các khoản ngoài đề. Không dùng dữ liệu hồ sơ, tài khoản hay thông tin ngân hàng thật.

Các kết quả tính trong bài là **kết quả mong đợi**. Chưa có thao tác SAP nào được thực hiện thay người học. Khi dùng môi trường thực hành, ghi kết quả quan sát, điều kiện chọn và định danh chứng từ riêng; không lấy đáp án điền vào cột quan sát rồi đánh dấu đạt.

## 2. Bốn câu hỏi phải trả lời với mỗi khoản tiền

| Câu hỏi | Bằng chứng chủ yếu |
|---|---|
| Vì sao có khoản này? | Công, phép, khoản bổ sung hoặc hồ sơ được duyệt |
| Khoản này thuộc ai và thời gian nào? | Định danh người/employment, ngày gốc và khoảng hiệu lực |
| Vì sao vào tài khoản và cost center này? | Kết quả payroll, mapping, quy tắc hạch toán và account assignment |
| Khoản đã được ghi sổ/thanh toán đến đâu? | Posting run, chứng từ FI/CO, cấn trừ và phản hồi thanh toán |

Không dùng đáp án của một câu để thay ba câu còn lại. Ví dụ chứng từ FI cân Nợ/Có chỉ chứng minh cân đối hình thức của chứng từ; nó không tự xác nhận giờ công hay cost center đúng.

### 2.1. Phân biệt các tầng dữ liệu

~~~text
Quyết định và hồ sơ nhân viên có hiệu lực
    → bảng công và đầu vào được duyệt
    → kết quả tính lương đúng kỳ/lần xử lý
    → thông tin được chọn để hạch toán
    → posting run và chứng từ tổng hợp
    → chứng từ FI/CO được ghi nhận
    → cấn trừ, thanh toán và đối chiếu liên quan
~~~

SAP mô tả Posting to Accounting là giao diện đánh giá dữ liệu từ payroll result, tạo chứng từ tổng hợp và ghi vào Accounting. Những dòng tổng hợp vẫn có thể truy về kết quả của nhân viên bằng chức năng có kiểm soát quyền. [SAP Help — Posting to Accounting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/772870eb2306434f8dd1f225b704b8ee/5f3ac2531bb9b44ce10000000a174cb4.html)

Bởi vậy, “đã có payroll result” và “đã ghi sổ” là hai trạng thái khác nhau. Một kết quả đã có nhưng chưa được chọn vào posting run hoặc posting còn lỗi không được coi là chi phí đã ghi trong FI.

### 2.2. FI và CO là hai góc nhìn cần đối chiếu

FI giải thích giá trị trên tài khoản kế toán; CO giải thích trách nhiệm và đối tượng chịu chi phí. Trong S/4HANA, cost element được biểu diễn trong hệ thống tài khoản G/L và Universal Journal, nên không yêu cầu tạo lại một bộ chi phí chỉ để có góc nhìn CO. [SAP Help — Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html)

Không cộng 9.700.000 nhìn ở FI với 9.700.000 nhìn theo cost center rồi gọi chi phí là 19.400.000. Chúng có thể là hai cách đọc cùng một giá trị. Mục tiêu là giải thích quan hệ, không nhân đôi.

Tùy kiến trúc, dữ liệu HR/payroll và Accounting có thể ở các hệ khác nhau. Phải xác nhận sản phẩm, release, company code, controlling area, ledger, loại tiền và phương án tích hợp trước khi chọn công cụ.

## 3. Chuẩn bị phạm vi trước khi mở báo cáo

### 3.1. Tờ điều kiện đối chiếu

| Điều kiện | Cần ghi cụ thể |
|---|---|
| Người cần truy | Khóa nhân viên trong ca và khóa thực tế tại từng hệ |
| Quan hệ việc làm | Employment/PERNR hoặc khóa tương ứng của phương án |
| Công ty | Company code và phạm vi tổ chức cần xem |
| Thời gian nguồn | Khoảng ngày công và hồ sơ có hiệu lực |
| Payroll | Kỳ, loại chạy, số thứ tự/định danh result khi có |
| Trạng thái result | Kết quả hiện hành, kết quả trước hay một ảnh chụp đã khóa |
| Hạch toán | Posting run, loại chạy simulation/live, ngày ghi sổ |
| Sổ kế toán | Ledger, currency và nhóm tài khoản |
| Đối tượng chi phí | Cost center hoặc đối tượng khác trong phạm vi |
| Điều chỉnh | Hồi tố, reversal, gửi lại hoặc bổ sung được bao gồm |
| Quyền | Người nào được xem tổng, xem chi tiết và truy về cá nhân |

Nếu một báo cáo lấy tất cả tháng 8 còn báo cáo kia chỉ lấy RET-07, hai tổng không cùng phạm vi. Không sửa số để làm chúng bằng nhau; trước hết thu hẹp đúng tập dữ liệu.

### 3.2. Những mốc thời gian dễ bị nhầm

| Mốc | Ý nghĩa |
|---|---|
| Ngày có hiệu lực hồ sơ | Từ khi đơn vị, cost center hoặc thông tin nhân sự áp dụng |
| Ngày làm việc/nghỉ gốc | Ngày phát sinh quyền lợi hoặc nghĩa vụ trong ca |
| Ngày phê duyệt | Khi dữ kiện được người có thẩm quyền chấp thuận |
| Kỳ tính cho dữ liệu | Thời kỳ mà payroll result phản ánh |
| Kỳ xử lý | Khi kết quả được tính hoặc tính lại |
| Ngày ghi sổ | Quyết định kỳ kế toán xuất hiện khoản ghi nhận |
| Ngày thanh toán | Ngày phản hồi thực tế của khoản chi theo quy trình |

Trong SAP payroll có khái niệm for-period và in-period để phân biệt kỳ được tính với kỳ thực hiện tính. Không dùng một nhãn tháng duy nhất thay cho cả hai khi có hồi tố. [SAP Help — Retroactive Payroll Processing](https://help.sap.com/doc/533181c99bdb4b588b56a53c5aec01b9/2511/en-US/Retroactive_Payroll_Processing_Test_Script_10F.pdf#page=3)

Không tự gán các mã result kỹ thuật cho HR-07 nếu đề chưa cung cấp. Bài dùng L-07 và RET-07 làm tham chiếu nghiệp vụ; khi thực hành cần nối chúng với kết quả thật của môi trường.

### 3.3. Quy ước dấu và đơn vị

Trong bảng tính của bài:

- Chi phí tăng được trình bày dương.
- Bảng bút toán ghi rõ Nợ/Có.
- Số dư tạm ứng là dư Nợ; số dư lương phải trả là dư Có.
- Số tiền dùng VND, không tự chuyển sang nghìn hoặc triệu khi chép kết quả.

Trong công cụ thực tế, dấu có thể được thể hiện theo layout hoặc tài khoản. Ghi quy tắc dấu trước khi cộng; không lấy trị tuyệt đối của mọi dòng vì reversal hoặc cấn trừ sẽ bị biến thành phát sinh tăng.

## 4. Điểm xuất phát: hồ sơ có hiệu lực và định danh

### 4.1. Dữ kiện HR-07 cần dùng

NV-07 vào làm ngày **01/07/2026**, theo **TD-07**, mã đăng nhập **U-07**. DC-07 được duyệt ngày **13/07**, có hiệu lực từ **00:00 ngày 16/07**.

| Phân công | Từ ngày | Đến hết ngày | Đơn vị | Cost center | Người duyệt công |
|---|---|---|---|---|---|
| NV-07/A | 01/07 | 15/07 | A | CC-A | QL-A |
| NV-07/B | 16/07 | 31/08 | B | CC-B | QL-B |

Hai đơn vị thuộc NS01. Một nhân viên có hai bản ghi phân công, không phải hai nhân viên. Nhập lại TD-07 hoặc DC-07 cùng mã/nội dung không tạo thêm người.

Không lấy trạng thái hiện tại B để ghi lại toàn bộ công của tháng 7 vào CC-B. Cũng không lấy đơn vị A lúc hire để giữ mọi chi phí tương lai về CC-A.

### 4.2. Bảng liên hệ khóa cần lập trong môi trường

| Lớp | Tham chiếu ca | Cần xác nhận khi thực hành |
|---|---|---|
| Quyết định hire | TD-07 | Tham chiếu được lưu ở hệ nguồn |
| Người | NV-07 | Person/PERNR hoặc khóa phù hợp |
| Tài khoản đăng nhập | U-07 | Liên hệ người dùng với hồ sơ, không dùng làm khóa mọi chứng từ |
| Phân công | NV-07/A, NV-07/B | Các khoảng ngày thật trong hệ |
| Quyết định thay đổi | DC-07 | Sự kiện, nội dung và hiệu lực |
| Kết quả lương | L-07, RET-07 | Kỳ, loại chạy, sequence/result thực tế |
| Hạch toán | JL-07-A/B, JL-RET-07 | Posting run và khóa FI/CO tương ứng |

Tên, email hoặc U-07 không được coi là bằng chứng duy nhất của việc ghép đúng nhân viên. Đề chưa cung cấp personnel number kỹ thuật; không tự đoán một PERNR rồi dùng để truy.

### 4.3. Đọc lịch sử thay vì chỉ ảnh chụp hiện tại

Mở dữ liệu theo ngày 15/07 và 16/07 để kiểm hai phía của biên. Đọc tham chiếu DC-07 và hiệu lực; ngày duyệt 13/07 không phải ngày chuyển sang B.

Nếu hệ nguồn EC sao chép xuống payroll/HCM, kiểm cả nguồn và dữ liệu nhận. Nếu hệ HCM giữ dữ liệu nguồn, dùng chức năng lịch sử/hiệu lực tương ứng. Không yêu cầu một màn hình EC trong kiến trúc không sử dụng EC làm core HR.

Ở payroll theo mô hình SAP HCM, thông tin liên quan hạch toán có thể gồm RT, WPBP và các quan hệ phân bổ C0/C1. Cần đọc tham chiếu của kết quả, không mặc định cost center trong master hiện tại là toàn bộ cơ sở hạch toán. [SAP Help — Posting-Relevant Information in the Payroll Result](https://help.sap.com/docs/help/b0204ee323dc4879b37e3cad3528ecc5/b718dd5321e8424de10000000a174cb4.html)

Các tên này là cấu trúc kết quả được tài liệu SAP mô tả. Không yêu cầu chỉnh bảng hoặc coi HR-07 đã có sẵn cấu trúc kỹ thuật cụ thể khi chưa mở môi trường.

### 4.4. Kiểm nhánh MAP-07 trước khi truy tiền

Nếu hệ đích chưa có CC-B khi nhận DC-07:

1. Ghi **MAP-07**.
2. Chặn chốt lương NV-07.
3. Không tự gán toàn bộ tháng về CC-A.
4. Đồng bộ CC-B, gửi bù DC-07 và chạy lại.
5. Kiểm hai khoảng ngày không hở/chồng và không tạo người/phân công thừa.
6. Chỉ bỏ chặn sau khi HR và kế toán ký xác nhận.

Một lỗi danh mục chưa giải quyết có thể làm việc truy cost center không có cơ sở. Không dùng việc bảng lương đã chạy được làm lý do bỏ qua MAP-07.

## 5. Từ công đã duyệt đến L-07

### 5.1. Dữ liệu đầu vào đã chốt

Lịch giả lập thứ Hai đến thứ Sáu, 8 giờ/ngày. Đầu vào được duyệt lúc **18:00 ngày 31/07**:

| Bảng công | Cost center | Giờ thường | Giờ phép | Giờ thêm | Phụ cấp một lần |
|---|---|---:|---:|---:|---:|
| TS-A | CC-A | 80 | 8 | 0 | 0 |
| TS-B | CC-B | 96 | 0 | 4 | 200.000 |
| **Tổng** | | **176** | **8** | **4** | **200.000** |

Ngày 09/07 nghỉ 8 giờ phép có lương; số dư đầu 16, cuối 8 giờ. Bốn giờ thêm B diễn ra ngày 21/07. QL-A và QL-B đã duyệt phần mình trước khóa.

Giờ theo lịch là **184 = 176 thường trong ca + 8 phép**. Giờ thêm nằm ngoài giờ thường. Không đưa 4 giờ thêm vào lịch để giải thích chênh lệch lịch.

### 5.2. Đối chiếu theo quy tắc tiền của ca

Giờ thường và phép cùng **50.000 đồng/giờ**. Giờ thêm đã duyệt trả trọn **75.000 đồng/giờ**. Không cộng thêm cơ bản vào giá trọn này.

| Khoản | CC-A | CC-B | Tổng |
|---|---:|---:|---:|
| Giờ thường | 4.000.000 | 4.800.000 | 8.800.000 |
| Phép có lương | 400.000 | 0 | 400.000 |
| Giờ thêm | 0 | 300.000 | 300.000 |
| Phụ cấp một lần | 0 | 200.000 | 200.000 |
| **L-07** | **4.400.000** | **5.300.000** | **9.700.000** |

~~~text
A = (80 + 8) × 50.000 = 4.400.000
B = 96 × 50.000 + 4 × 75.000 + 200.000 = 5.300.000
Tổng = 9.700.000
~~~

Giờ phép 400.000 đã nằm trong A; không cộng thêm một lần nữa vào 4.400.000. Phụ cấp 200.000 là một lần cho B, không chia lại cho A ngoài dữ kiện.

### 5.3. Đọc đúng kết quả lương

Khi mở payroll result của môi trường, cần ghi:

- Khóa nhân viên, loại chạy và định danh kết quả.
- Kỳ được tính và kỳ xử lý.
- Các thành phần tương ứng giờ thường, phép, thêm và phụ cấp.
- Số lượng, đơn vị, rate/amount theo cách tính đang dùng.
- Các khoảng hoặc tham chiếu phân bổ chi phí.
- Trạng thái và quan hệ với kết quả trước nếu có.

Không cộng tất cả wage type trong kết quả. Một số dòng có thể là tổng kỹ thuật, cơ sở tính hoặc chuyển tiếp cùng một số tiền. Phải chọn các dòng phù hợp định nghĩa, rồi nối sang các dòng liên quan hạch toán.

Trong ca, 9.700.000 là tổng chi phí L-07 theo các khoản đã cho. Không tự thêm thuế, bảo hiểm, khoản doanh nghiệp đóng hoặc lương tháng 8.

### 5.4. Chọn kết quả hiện hành và ảnh chụp lịch sử

SAP payroll có status indicator phân biệt kết quả hiện hành và các kết quả trước khi hồi tố. Kết quả cũ không đơn giản biến mất chỉ vì đã có kết quả mới. [SAP Help — Status Indicator](https://help.sap.com/docs/HR_RENEWAL_SPV/2e3260fb541e4489b509e98484870f35/f24ddd538636424de10000000a174cb4.html)

Vì vậy, phải nói rõ đang kiểm “L-07 đã khóa lúc chốt đầu tiên” hay “kết quả nhìn theo tháng làm việc sau hồi tố”. Không lấy cả kết quả cũ và kết quả mới cộng dồn như hai đợt chi phí độc lập.

Nếu công cụ chỉ hiện kết quả mới nhất, cần tìm chức năng xem lịch sử được quyền hoặc nhờ người phụ trách payroll cung cấp bằng chứng đúng phạm vi; không suy rằng kết quả ban đầu bị xóa.


## 6. Truy từ payroll result đến posting run

### 6.1. Posting to Accounting tạo lớp chứng từ riêng

SAP mô tả quy trình Posting to Accounting theo các bước: đánh giá payroll result, tạo posting document tổng hợp, kiểm tra, giải phóng, ghi vào Accounting và kiểm tra tính đầy đủ. Một posting run có số định danh và trạng thái theo từng giai đoạn. [SAP Help — Technical Sequence of Posting](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/749809c7d9fa45109f25cadf78827f31/b118dd5321e8424de10000000a174cb4.html)

Khi thực hành, lập bảng:

| Lớp | Tham chiếu cần ghi |
|---|---|
| Payroll result | Người, kỳ, loại chạy, kết quả hiện hành |
| Posting run | Số run, mô phỏng/live, ngày tạo, trạng thái |
| Posting document | Chứng từ tổng hợp được tạo |
| Accounting document | Chứng từ FI/CO thực tế sau ghi |
| Chi tiết truy vết | Chỉ dùng quyền phù hợp để nối dòng với payroll/person |

Không coi posting run là chứng từ FI cuối cùng. Cũng không coi số chứng từ FI xuất hiện là bằng chứng payroll result đã đúng.

### 6.2. Chứng từ tổng hợp và truy vết có quyền

Posting to Accounting tạo thông tin tổng hợp để Accounting nhận phần cần thiết. SAP nêu các dòng tổng hợp vẫn có thể truy ngược về payroll result của personnel number khi có quyền. [SAP Help — Performing Postings](https://help.sap.com/docs/HR_RENEWAL_SPV/5bcdf611737f42de8c3cd8229b815306/d818dd5321e8424de10000000a174cb4.html)

Khi đối chiếu nhân viên NV-07:

1. Mở posting document hoặc danh sách phù hợp với kỳ.
2. Xác định dòng chi phí CC-A/CC-B và khoản phải trả theo scope.
3. Dùng revision information/technical trace có quyền để xem payroll result, kỳ, wage type và account assignment làm cơ sở.
4. Đối chiếu tổng chi tiết truy được với dòng tổng hợp.
5. Không tải chi tiết lương cá nhân vào báo cáo gửi người không có quyền.

Tài liệu SAP cũng mô tả revision information cho phép xem wage types, personnel numbers, payroll periods, accounts và account assignment của dòng tổng hợp với quyền phù hợp. [SAP Help — Displaying Revision Information](https://help.sap.com/docs/help/a95e3c6d513f4c739be989372effc821/0b19dd5321e8424de10000000a174cb4.html?version=604+HRSP+K4)

### 6.3. Bản đồ tài khoản và symbolic account

Trong SAP HCM, wage type không nhất thiết gán trực tiếp vào G/L. Hệ thống có thể đi qua symbolic account, employee grouping rồi mới xác định G/L account. [SAP Help — Symbolic Account](https://help.sap.com/docs/HR_RENEWAL_SPV/003268492d214c4ba6552d87bd57028c/9018dd5321e8424de10000000a174cb4.html)

Vì vậy khi thấy số chi phí sai tài khoản:

- Kiểm wage type nào có trong payroll result.
- Kiểm posting characteristics của wage type.
- Kiểm symbolic account được xác định.
- Kiểm employee grouping/account determination theo key date.
- Kiểm G/L và account assignment cuối cùng.
- Kiểm cost center lấy từ khoảng WPBP/C0/C1 hoặc mapping tương ứng.

Không sửa số tiền payroll để bù một lỗi mapping tài khoản. Nếu wage type đúng nhưng G/L sai, sửa cấu hình hạch toán theo quyền và kiểm lại posting run.

### 6.4. Đối tượng chi phí và khoảng hiệu lực

Tài liệu SAP mô tả cost assignment trong payroll result có thể dựa trên bảng Work Center/Basic Pay (WPBP), Cost Distribution (C0) hoặc Cost Distribution from Different Infotypes (C1). Khi không có phân bổ khác, hệ có thể dùng master cost center của partial period phù hợp. [SAP Help — Posting-Relevant Information in the Payroll Result](https://help.sap.com/docs/help/b0204ee323dc4879b37e3cad3528ecc5/b718dd5321e8424de10000000a174cb4.html)

Trong HR-07, mục tiêu nghiệp vụ là:

~~~text
Khoảng A 01/07–15/07 → CC-A → JL-07-A 4.400.000
Khoảng B 16/07–31/07 → CC-B → JL-07-B 5.300.000
~~~

Nếu posting dồn cả 9.700.000 vào CC-A, kiểm:

1. Khoảng WPBP/assignment có cả hai partial period chưa.
2. Bảng công TS-B có tham chiếu CC-B đúng không.
3. Chi phí phân bổ có override khác được cấu hình không.
4. Wage type có bỏ qua cost assignment từ C1/C0 theo posting characteristic không.
5. Key date cấu hình có đúng thời điểm không.
6. Kết quả chạy sau MAP-07 đã được tạo lại đúng chưa.

Không tự chuyển dòng B sang A chỉ vì CC-B thiếu trong hệ nhận. Ca yêu cầu chặn và xử lý MAP-07.

### 6.5. FI/CO và số tiền tổng hợp

Tùy cấu hình, chi phí nhân sự có thể vào cost center, order, WBS hoặc đối tượng khác. SAP mô tả Cost Accounting nhận các chi phí được gán cho cost center hoặc account assignment object. [SAP Help — Posting to Accounting Integration](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/772870eb2306434f8dd1f225b704b8ee/5f3ac2531bb9b44ce10000000a174cb4.html)

Ca giả định chỉ dùng CC-A và CC-B. Không thêm profit center, order hoặc WBS khác. Nếu hệ thực tế có nhiều đối tượng, ghi rõ phần nào thuộc bài và phần nào ngoài scope.

## 7. Đối chiếu L-07 với FI/CO trong ca chính

### 7.1. Cầu nối chi phí tháng 7

| Bước | Số tiền |
|---|---:|
| Giờ thường A: 80×50.000 | 4.000.000 |
| Phép có lương A: 8×50.000 | 400.000 |
| **CC-A/L-07-A** | **4.400.000** |
| Giờ thường B: 96×50.000 | 4.800.000 |
| Giờ thêm B: 4×75.000 | 300.000 |
| Phụ cấp B | 200.000 |
| **CC-B/L-07-B** | **5.300.000** |
| **Tổng L-07** | **9.700.000** |

Chứng từ giả lập:

| Ngày | Mã | Nợ | Có | Số tiền |
|---|---|---|---|---:|
| 31/07 | JL-07-A | Chi phí CC-A | Lương phải trả | 4.400.000 |
| 31/07 | JL-07-B | Chi phí CC-B | Lương phải trả | 5.300.000 |

Các mã JL-07-A/B là dữ kiện bài, không phải tên giao dịch hoặc số chứng từ chuẩn SAP. Trong môi trường, nối chúng với posting document/accounting document thật nếu được phép.

### 7.2. Kiểm cân đối và không cộng trùng

Theo bảng giả định:

~~~text
Tổng Nợ chi phí = 4.400.000 + 5.300.000 = 9.700.000
Tổng Có lương phải trả = 9.700.000
~~~

Cân Nợ/Có không có nghĩa tài khoản hoặc cost center chắc chắn đúng. Cần kiểm từng dòng:

- CC-A nhận đúng 4.400.000.
- CC-B nhận đúng 5.300.000.
- Lương phải trả tổng hợp đúng 9.700.000.
- Không có dòng RET-07 150.000 trong posting run tháng 7 đầu tiên.
- Không có posting lặp từ chạy lại cùng L-07.

Nếu một báo cáo CO chỉ hiện chi phí CC-A 9.700.000, tổng FI vẫn có thể cân. Đó là lỗi phân bổ hoặc account assignment cần điều tra, không phải lý do đổi bảng công.

### 7.3. Tạm ứng, cấn trừ và số tiền còn phải trả

Ngày 10/07:

| Mã | Nợ | Có | Số tiền |
|---|---|---|---:|
| ADV-07 | Tạm ứng | Tiền gửi | 1.000.000 |

Ngày 31/07:

| Mã | Nợ | Có | Số tiền |
|---|---|---|---:|
| OFF-07 | Lương phải trả | Tạm ứng | 1.000.000 |

Sau OFF-07:

~~~text
Chi phí tháng 7 = 9.700.000
Lương phải trả trước cấn trừ = 9.700.000
Trừ tạm ứng = 1.000.000
Còn phải trả = 8.700.000
Tạm ứng còn dư = 0
~~~

ADV-07 đã là dòng tiền ra ngày 10/07, nhưng không phải chi phí lương mới ngày 10/07. OFF-07 giảm phải trả và xóa tạm ứng; không giảm chi phí L-07.

### 7.4. Thanh toán BK-07 và điều kiện tất toán

Ngày 03/08, BK-07:

| Mã | Nợ | Có | Số tiền |
|---|---|---|---:|
| BK-07 | Lương phải trả | Tiền gửi | 8.700.000 |

Theo đề, CHI-07 có một dòng NV-07 nhưng biên nhận file chưa đủ để tất toán. Chỉ đối chiếu khi có BK-07 ngày 03/08.

Cầu nối tiền ra:

~~~text
ADV-07 1.000.000
+ BK-07 8.700.000
= 9.700.000 tiền ra liên quan L-07
~~~

Không gọi 8.700.000 là tổng chi phí. Không cộng ADV-07 vào chi phí lần thứ hai nếu đã dùng nó để giải thích tiền ra.

## 8. Truy hồi tố RET-07 đến chứng từ FI/CO

### 8.1. Dữ kiện OT-07

- Ngày 14/07: 2 giờ thêm bị bỏ sót; ngày gốc thuộc A/CC-A.
- Ngày 05/08: QL-A xác nhận phiếu OT-07.
- Ngày 06/08: HR duyệt bổ sung qua quy trình hồi tố.
- Chênh lệch: 2×75.000 = 150.000.
- Giữ nguyên L-07 đã khóa.
- RET-07 ghi 150.000 trong tháng 8 về CC-A.
- Người duyệt bác chuyển khoản sang CC-B.

### 8.2. Cầu nối RET-07

| Bước | Số tiền |
|---|---:|
| OT-07: 2 giờ × 75.000 | 150.000 |
| JL-RET-07: Chi phí CC-A | 150.000 |
| BK-RET-07: Lương phải trả → Tiền gửi | 150.000 |

Theo phạm vi chứng từ đề:

~~~text
Chi phí theo kỳ ghi sổ:
Tháng 7 = 9.700.000
Tháng 8 =   150.000
Tổng      = 9.850.000

Chi phí theo tháng làm việc:
CC-A = 4.550.000
CC-B = 5.300.000
Tổng  = 9.850.000
~~~

Hai báo cáo là hai cách nhóm cùng phạm vi. Không cộng tháng 7 và tháng 8 với CC-A/CC-B lần nữa.

### 8.3. Truy kết quả payroll hồi tố

Nếu hệ payroll có khái niệm kết quả FOR-period/IN-period, ghi cả hai. Một khoản RET-07 có thể được tính trong kỳ xử lý sau nhưng thuộc ngày/kỳ gốc trước đó. Tài liệu SAP mô tả kết quả hồi tố có thể giữ bản trước và tạo bản hiện hành; việc truy cần phân biệt A/P/O hoặc trạng thái tương ứng. [SAP Help — Retroactive Payroll Processing Test Script](https://help.sap.com/doc/533181c99bdb4b588b56a53c5aec01b9/2511/en-US/Retroactive_Payroll_Processing_Test_Script_10F.pdf#page=10)

Trong bài, không tự đặt mã kỳ kỹ thuật. Chỉ cần ghi:

| Thuộc tính | Giá trị nghiệp vụ |
|---|---|
| Ngày công gốc | 14/07 |
| Ngày duyệt bổ sung | 06/08 |
| Kỳ ghi bổ sung theo đề | Tháng 8 |
| Khoản chênh | 150.000 |
| Cost center | CC-A |
| L-07 | Giữ nguyên |
| Kết quả cuối | Không chi phí/khoản chi thứ hai khi phát lại |

### 8.4. Không truy RET-07 về B vì người hiện tại ở B

Nếu dùng assignment hiện tại tại ngày truy (06/08) thay ngày công gốc, hệ có thể đưa 150.000 về CC-B. Ca yêu cầu bác phương án này. Điều tra nguồn ngày gốc, khoảng hiệu lực và rule phân bổ trước khi sửa cost center.

Một khoản bổ sung có thể được ghi sổ tháng 8 nhưng vẫn thuộc trách nhiệm A của ngày 14/07. Đây là lý do báo cáo theo tháng làm việc và kỳ ghi sổ khác nhau nhưng cùng phải cầu nối về 9.850.000.

### 8.5. Bảng số dư xuyên suốt các chứng từ

Đề cho số dư đầu kỳ tạm ứng và lương phải trả bằng 0. Bảng dưới đây chỉ xét bảy chứng từ được nêu trong HR-07, không bao gồm nghiệp vụ ngân hàng hoặc payroll khác.

| Sau chứng từ | Chi phí lũy kế | Tạm ứng dư Nợ | Lương phải trả dư Có | Tiền đã ra lũy kế |
|---|---:|---:|---:|---:|
| Đầu phạm vi | 0 | 0 | 0 | 0 |
| ADV-07, 10/07 | 0 | 1.000.000 | 0 | 1.000.000 |
| JL-07-A, 31/07 | 4.400.000 | 1.000.000 | 4.400.000 | 1.000.000 |
| JL-07-B, 31/07 | 9.700.000 | 1.000.000 | 9.700.000 | 1.000.000 |
| OFF-07, 31/07 | 9.700.000 | 0 | 8.700.000 | 1.000.000 |
| BK-07, 03/08 | 9.700.000 | 0 | 0 | 9.700.000 |
| JL-RET-07, 06/08 | 9.850.000 | 0 | 150.000 | 9.700.000 |
| BK-RET-07, 07/08 | 9.850.000 | 0 | 0 | 9.850.000 |

Thứ tự JL-07-A rồi JL-07-B trong bảng chỉ giúp tính lũy kế theo dữ kiện; không suy đây là thứ tự thời gian kỹ thuật của hai chứng từ cùng ngày. Nếu màn hình gộp chúng, vẫn phải chứng minh chi phí 4.400.000/5.300.000 và nghĩa vụ 9.700.000 trước OFF-07.

Dùng bảng để trả lời các câu hỏi cụ thể:

- Sau OFF-07 ngày 31/07, vẫn còn nợ nhân viên 8.700.000; không báo đã thanh toán hết.
- Sau BK-07 ngày 03/08, nghĩa vụ L-07 đã được giải quyết trong phạm vi ca; khoản RET-07 chưa phát sinh ở mốc này.
- Sau JL-RET-07 ngày 06/08, lại có phải trả 150.000 do bổ sung mới.
- Sau BK-RET-07 ngày 07/08, hai số dư theo đề trở về 0.

Không đọc số dư cuối 0 để suy rằng ở mọi mốc trước đó cũng 0. Mỗi báo cáo theo ngày phải chọn đủ chứng từ phát sinh đến đúng thời điểm.

### 8.6. Kiểm biến động trước khi kiểm số dư

Số dư bằng 0 có thể che một cặp ghi thừa cân nhau. Ví dụ trên bản sao kiểm lỗi, nếu phát lại JL-RET-07 tạo thêm chi phí 150.000 và phát lại BK-RET-07 cũng tạo thêm khoản chi 150.000, lương phải trả có thể vẫn về 0 nhưng tổng chi phí và tiền ra thành 10.000.000. Nhánh này là lỗi minh họa, không thay dữ kiện HR-07.

Vì vậy cần kiểm đồng thời:

~~~text
Số dư đúng tại mốc
+ tập chứng từ đúng theo tham chiếu
+ tổng phát sinh đúng
+ không có tác động nghiệp vụ lặp
~~~

Sự bằng nhau giữa tổng chi phí và tiền ra cuối phạm vi cũng chưa đủ nếu cả hai cùng bị nhân đôi. Kiểm tham chiếu OT-07, RET-07 và BK-RET-07 là yêu cầu bổ sung bên cạnh phép cộng.

### 8.7. Truy ngược từ một dòng bất thường

Giả sử người kiểm tra nhận câu hỏi: “Vì sao CC-A có thêm 150.000 trong tháng 8 trong khi NV-07 đang ở B?” Trình tự làm việc có thể tái lập:

1. Ghi điều kiện báo cáo: NS01, kỳ ghi sổ tháng 8, VND, đúng ledger và tài khoản chi phí trong phạm vi.
2. Chọn dòng tăng 150.000; ghi khóa chứng từ thực tế và tham chiếu JL-RET-07.
3. Dùng liên hệ posting để tìm RET-07 hoặc kết quả payroll tương ứng, theo quyền.
4. Xác minh khoản đó chỉ là chênh lệch, không phải toàn bộ kết quả tháng 7 được ghi thêm.
5. Truy đến OT-07: 2 giờ, ngày công 14/07, xác nhận 05/08 và HR duyệt 06/08.
6. Mở lịch sử phân công của NV-07 tại 14/07: A/CC-A.
7. Đối chiếu 2×75.000=150.000 và quyết định bác chuyển khoản sang CC-B.
8. Ghi kết luận có căn cứ: chi phí ghi tháng 8, thuộc công tháng 7 và trách nhiệm A trong ca.

Không chỉ chụp hồ sơ hiện tại B rồi kết luận dòng CC-A sai. Ngược lại, không chỉ thấy chữ “retro” mà bỏ qua xác minh ngày gốc và số lượng.

### 8.8. Truy xuôi khi cần tìm một khoản chưa xuất hiện

Câu hỏi khác là: “OT-07 đã được duyệt nhưng chưa thấy chi phí ở Finance.” Khi đó bắt đầu ở nguồn:

~~~text
OT-07 đúng và đã được duyệt?
    → RET-07 có kết quả chênh 150.000?
    → kết quả đã đủ điều kiện được chọn vào posting?
    → posting run đã tạo tài liệu hay còn lỗi?
    → tài liệu đã ghi vào Accounting?
    → báo cáo Finance có chọn đúng kỳ/ngày/tài khoản/ledger?
~~~

Tại điểm đầu tiên không có bằng chứng, giữ trạng thái “chưa xác nhận” và chuyển người phụ trách lớp đó. Không tạo journal bổ sung thủ công trong FI ngay khi chưa biết posting đang chờ hoặc đã ghi ở kỳ khác.

Nếu nguồn đúng và Accounting đã có chứng từ nhưng báo cáo không hiển thị, kiểm bộ lọc và định nghĩa báo cáo. Nếu payroll chưa có RET-07, sửa FI không giải quyết được nguồn kết quả thiếu.

## 9. Kiểm tra posting run và tính đầy đủ

### 9.1. Simulation trước live run

SAP khuyến nghị mô phỏng posting run để phát hiện lỗi posting-relevant trước và sau payroll. Quy trình live gồm tạo run, kiểm tra, giải phóng, ghi chứng từ và kiểm tra accounting documents. [SAP Help — Payroll and Post-Payroll Processing Test Script](https://help.sap.com/doc/92877cc12a9c4684b0c8179ce119b980/2505/en-US/Payroll_and_Post_Payroll_Processing_Test_Script_10D.pdf#page=65)

Trong bài thực hành:

1. Chọn đúng NV-07 hoặc phạm vi được giao.
2. Chạy simulation theo quyền, không ghi sổ.
3. Kiểm account assignment, cost center và lỗi.
4. So với kết quả mong đợi 4.400.000/5.300.000.
5. Chỉ khi đủ điều kiện, tạo live posting run theo phân quyền.
6. Ghi số run, trạng thái và chứng từ được tạo.
7. Kiểm tính đầy đủ, không lặp và không bỏ result.

Không gọi simulation là chứng từ FI đã ghi. Không chạy live run trên môi trường thật khi chưa có ủy quyền riêng; trong bài, chỉ mô tả thao tác kiểm thử.

### 9.2. Trạng thái posting run

Posting run có thể có trạng thái như Documents created, Incorrect documents, Deleted hoặc đang chạy tùy phiên bản. SAP khuyến nghị kiểm trạng thái, lỗi và lịch sử; run sai phải xử lý theo quy trình được hỗ trợ trước khi tạo run mới. [SAP Help — Checking a Posting Run](https://help.sap.com/docs/help/a95e3c6d513f4c739be989372effc821/e118dd5321e8424de10000000a174cb4.html)

Bảng ghi nhận:

| Trường | Kết quả thực tế cần ghi |
|---|---|
| Run ID | Mã thật của môi trường |
| Loại | Simulation/live |
| Kỳ chọn | Company code, payroll area, period, employee |
| Trạng thái | Chưa tạo, đang chạy, lỗi, document created, posted… |
| Số dòng | Tổng dòng hợp lệ/lỗi/bị loại |
| Lỗi | Mã và nội dung được phép ghi |
| Accounting doc | Số chứng từ sau ghi nếu có |
| Completeness | Đã kiểm/đang chờ |
| Người thực hiện | Theo quyền và audit |

Không tạo run thứ hai chỉ vì chưa đọc xong run đầu. Trước retry, kiểm xem result đã bị đánh dấu evaluated, document đã tạo một phần hay accounting đã ghi.

### 9.3. Kiểm tính đầy đủ

Một kiểm tính đầy đủ phải trả lời:

- Payroll result nào trong phạm vi cần được đánh giá?
- Result nào đã được chọn và đánh dấu?
- Result nào bị bỏ qua và vì sao?
- Có run lỗi một phần không?
- Có dòng chi phí CC-A/CC-B và phải trả tương ứng không?
- RET-07 có được chọn riêng sau khi được duyệt không?
- Có cùng một result bị hạch toán hai lần không?

SAP mô tả lựa chọn payroll results có thể ngăn đánh giá trùng; kiểm completeness là bước riêng trong quy trình posting. [SAP Help — Posting to Accounting](https://help.sap.com/docs/HR_RENEWAL_SPV/5bcdf611737f42de8c3cd8229b815306/d818dd5321e8424de10000000a174cb4.html)

Tổng FI cân không đủ để kết luận completeness. Một dòng bỏ sót và một dòng thừa có thể triệt tiêu nhau về tổng; cần so tập result, khóa và account assignment.

## 10. Hạch toán symbolic account, FI và CO

### 10.1. Chuỗi xác định tài khoản

Mô hình khái niệm:

~~~text
Wage type
    → posting characteristic
    → symbolic account
    → employee grouping/account determination
    → G/L account
    → debit/credit
    → cost center hoặc account assignment object
~~~

SAP mô tả symbolic account là lớp trung gian cho wage types và G/L. Gán symbolic account không nhất thiết 1:1 với G/L; nhiều symbolic account có thể vào cùng tài khoản hoặc phân theo nhóm nhân viên. [SAP Help — Account Determination](https://help.sap.com/docs/ERP_HCM_SPV/8fb375a863b64f54beb41d4b699c3c2d/bd18dd5321e8424de10000000a174cb4.html)

Khi kiểm EL-010, ghi lại mapping đã quan sát, không thay bằng tên tài khoản giả định nếu hệ thực tế dùng tên khác. Các con số JL-07-A/B chỉ là số liệu học tập, không phải mapping chuẩn.

### 10.2. CO nhận chi phí theo đối tượng

Posting to Accounting có thể ghi chi phí vào cost center, order hoặc đối tượng khác tùy cấu hình. Nếu doanh nghiệp có reposting hoặc phân bổ sau đó, phải tách khoản gốc với khoản phân bổ. [SAP Help — Posting to Accounting and CO](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/772870eb2306434f8dd1f225b704b8ee/5f3ac2531bb9b44ce10000000a174cb4.html)

Trong HR-07, không tạo phân bổ sau posting. Chi phí gốc phải nằm ở CC-A/CC-B theo khoảng ngày. Nếu có một báo cáo CO sau phân bổ, ghi rõ nó là góc nhìn khác và không cộng thêm với FI gốc.

### 10.3. Universal Journal và cost element

Trong S/4HANA, Account trong Universal Journal bao phủ G/L account và cost element. Cost element category cho biết loại dòng chi phí, nhưng không thay bằng chứng từ nguồn. [SAP Help — Cost Elements](https://help.sap.com/docs/PRODUCT_ID/5e23dc8fe9be4fd496f8ab556667ea05/82c2b70ff84c4eebb14fe45c12d5aed4.html)

Khi truy FI/CO:

- Ghi company code, ledger, fiscal year, posting date và currency.
- Kiểm tài khoản chi phí, tài khoản lương phải trả và cấn trừ tạm ứng.
- Kiểm cost center/đối tượng trên từng dòng.
- Dùng reference/document flow để nối posting về payroll run nếu được phép.
- Không lấy tổng bảng lương làm số tiền duy nhất để ghép vào mọi dòng FI.

## 11. Quyền truy vết và bảo vệ dữ liệu cá nhân

### 11.1. Ai được xem gì

Theo HR-07:

| Vai trò | Được làm trong ca | Không được làm |
|---|---|---|
| PAY-LAP | Lập dữ liệu bảng lương | Duyệt bảng hoặc phát hành lệnh chi |
| PAY-DUYET | Kiểm tra và duyệt theo phạm vi | Tự bỏ qua lỗi mapping/chặn |
| Kế toán | Ghi sổ và kiểm FI/CO | Sửa hồ sơ công nguồn không thuộc quyền |
| Thủ quỹ | Lập tệp theo quy trình | Tự duyệt chi nếu không được ủy quyền |
| Người duyệt chi | Duyệt độc lập | Tự lập và tự duyệt cùng lệnh |
| U-07 | Thao tác nghiệp vụ theo ngày/quyền | Xem lương người khác hoặc ghi sai đơn vị |
| QL-A/QL-B | Duyệt phần được giao | QL-A sửa hồ sơ hiện tại sau chuyển B |

Nhóm ERP nghiệp vụ đối chiếu bảng công, payroll và sổ cái; ERP triển khai xử lý nhật ký lỗi; SAP Functional truy hai khoảng đến chứng từ chi phí; Operations chứng minh quyền; Data Analytics kiểm số người và chi phí theo kỳ. Không cấp chi tiết payroll cá nhân cho BI-A/BI-AB ngoài yêu cầu ca.

### 11.2. Truy revision information có kiểm soát

Khi phải chứng minh dòng FI hình thành từ NV-07, dùng chức năng trace với vai trò được cấp. Xuất hoặc chia sẻ chỉ những trường cần thiết: mã đã che, kỳ, wage type/amount, account assignment và reference. Không sao chép toàn bộ payroll cluster hoặc thông tin ngân hàng.

Nếu không có quyền trace, ghi “chưa quan sát chi tiết do quyền” và chuyển bằng chứng cho người có thẩm quyền. Không dùng tài khoản admin chung để làm mất dấu người thực hiện.

### 11.3. Kiểm quyền theo ngày và phiên

Nhánh Fiori riêng của ca:

- 08:10 ngày 16/07: U-07 vẫn thấy app nhưng thao tác cho B bị từ chối do vai trò mới thiếu phạm vi B.
- Sau phê duyệt/chỉnh đúng phạm vi, 09:00 bằng phiên mới: yêu cầu cho B thành công, yêu cầu cho A bị từ chối.
- Đính kèm cả kết quả trước/sau.
- Không tạo U-07-B và không mở quyền xem lương để thử.

Trong nhánh TV-07, quyết định kết thúc có hiệu lực 00:00 ngày 01/09; thử trên bản sao, không tính thêm lương. Sau nghỉ, U-07 không đăng nhập/giao dịch; chỉ người có quyền lưu trữ tra lịch sử.

## 12. Đề thực hành EL-010 theo HR-07

### 12.1. Đề bài

Dùng đúng dữ kiện HR-07 và các quy ước trong bài. Trả lời trước khi xem phần tự đối chiếu:

1. Lập bảng từ NV-07/TD-07/DC-07 đến hai khoảng cost center.
2. Tính L-07 theo CC-A, CC-B; giải thích 184, 176, 8 và 4.
3. Từ L-07, lập bút toán giả định JL-07-A/B và kiểm Nợ/Có.
4. Nối ADV-07, OFF-07, BK-07; tính chi phí, lương phải trả trước/sau cấn trừ và tiền ra.
5. Tại sao không gọi BK-07 8.700.000 là chi phí tháng 7?
6. Tính RET-07 150.000 theo ngày gốc 14/07; xác định cost center.
7. Lập cầu nối theo kỳ ghi sổ và theo tháng làm việc sau hồi tố.
8. Nêu điều kiện cần kiểm trước bỏ chặn MAP-07.
9. Liệt kê các trường tối thiểu phải ghi khi truy một dòng FI/CO ngược về payroll.
10. Nêu sự khác nhau giữa posting run, posting document và accounting document.
11. Nếu tổng FI cân nhưng toàn bộ chi phí vào CC-A, kết luận và hướng khoanh vùng là gì?
12. Nếu phát lại BK-RET-07 tạo thêm 150.000, điều gì đã thất bại và cần kiểm trước khi sửa?
13. Đề xuất bằng chứng với quyền hạn chế, không chia sẻ dữ liệu payroll cá nhân ngoài phạm vi.

### 12.2. Tự đối chiếu

**Câu 1:** NV-07/A: 01–15/07, A/CC-A; NV-07/B: từ 16/07, B/CC-B. DC-07 duyệt 13/07 nhưng hiệu lực 16/07. Hai dòng là một nhân viên.

**Câu 2:** A=(80+8)×50.000=4.400.000; B=96×50.000+4×75.000+200.000=5.300.000; tổng 9.700.000. 184 giờ lịch = 176 thường + 8 phép; 4 OT ngoài lịch.

**Câu 3:**

~~~text
Nợ Chi phí CC-A 4.400.000 / Có Lương phải trả 4.400.000
Nợ Chi phí CC-B 5.300.000 / Có Lương phải trả 5.300.000
~~~

Tổng Nợ/Có 9.700.000.

**Câu 4:** ADV-07 tạo tạm ứng 1.000.000; OFF-07 cấn trừ làm tạm ứng còn 0 và phải trả giảm từ 9.700.000 xuống 8.700.000; BK-07 thanh toán 8.700.000. Chi phí vẫn 9.700.000; tiền ra gồm 1.000.000 ADV + 8.700.000 BK.

**Câu 5:** BK-07 là số còn phải trả sau cấn trừ tạm ứng, không phải chi phí. Chi phí nằm ở JL-07-A/B 9.700.000.

**Câu 6:** 2×75.000=150.000 về CC-A, vì ngày gốc 14/07 còn thuộc A. JL-RET-07 và BK-RET-07 theo ca dùng cùng số này.

**Câu 7:** Theo kỳ ghi sổ: tháng 7 9.700.000; tháng 8 150.000. Theo tháng làm việc: CC-A 4.550.000; CC-B 5.300.000. Cả hai tổng 9.850.000; không cộng chéo.

**Câu 8:** CC-B tồn tại và đúng hiệu lực; gửi bù DC-07 thành công; hai khoảng không hở/chồng; một người, không phân công trùng; công và cost mapping đúng; HR/kế toán ký. Chỉ sau đó bỏ chặn.

**Câu 9:** Ít nhất khóa người/employment, kỳ FOR/IN nếu có, result/run ID, posting date, company code, ledger/currency, account, wage type/amount, cost center, reference chứng từ và quyền/người truy.

**Câu 10:** Posting run là phiên xử lý có trạng thái; posting document là tài liệu tổng hợp được tạo trong run; accounting document là chứng từ FI/CO do Accounting ghi từ dữ liệu posting. Tên và màn hình cụ thể phụ thuộc release.

**Câu 11:** Tổng cân không đủ; lỗi account assignment hoặc partial period/mapping. Kiểm WPBP/C0/C1 hoặc tương đương, khoảng ngày, TS-B, MAP-07, wage type posting characteristic và cấu hình cost center.

**Câu 12:** Cơ chế nhận diện cùng sự kiện hoặc khóa chống lặp thất bại, hoặc người vận hành đã chạy create thay vì retry/confirm. Dừng phát lại, kiểm tác động đã tạo, tránh tạo thêm, đối chiếu BK-RET-07 và làm reversal/correction chỉ theo quy trình được phép.

**Câu 13:** Dùng số nhân viên/mã đã che, kỳ, số run, account assignment, wage type/amount tối thiểu; chia tổng FI/CO cho nhóm không cần lương chi tiết. Chỉ người có quyền dùng revision trace để chứng minh nguồn.

## 13. Bộ kiểm thử truy vết tái sử dụng

| Mã gợi ý | Tình huống | Kết quả cần chứng minh |
|---|---|---|
| TRACE-01 | Người có một cost center cả kỳ | Payroll result và FI/CO cùng cost assignment |
| TRACE-02 | Điều chuyển giữa kỳ | Hai khoảng WPBP/assignment phân bổ đúng |
| TRACE-03 | Công phép có lương | Không mất hoặc trả trùng giờ |
| TRACE-04 | Overtime giá trọn | Đúng rate/amount, không cộng base hai lần |
| TRACE-05 | Phụ cấp một lần | Vào đúng đơn vị/kỳ và không lặp |
| TRACE-06 | Tạm ứng cấn trừ | Phân biệt chi phí, phải trả và tiền ra |
| TRACE-07 | Hồi tố | Ngày gốc, kỳ xử lý, delta và cost center đúng |
| TRACE-08 | MAP-07 | Không bỏ chặn trước khi danh mục/assignment đúng |
| TRACE-09 | Posting run simulation/live | Không lặp, trạng thái và completeness đúng |
| TRACE-10 | FI/CO revision trace | Có thể truy tổng hợp về payroll có quyền |
| TRACE-11 | Retry cùng kết quả | Không tạo chứng từ thứ hai |
| TRACE-12 | Quyền hạn chế | Người dùng chỉ thấy dữ liệu theo nhiệm vụ |

### 13.1. Hồ sơ một ca cần giữ

~~~text
Mã ca:
Nhân viên/khóa đã che:
Hệ thống và release:
Kỳ dữ liệu và kỳ xử lý:
Ngày hiệu lực hồ sơ:
Dữ liệu công/payroll đã duyệt:
Điều kiện chọn payroll:
Kết quả mong đợi:
Kết quả quan sát:
Posting run và trạng thái:
Posting/accounting document:
FI/CO account assignment:
Truy vết được phép:
Chênh lệch:
Nguyên nhân đã xác nhận:
Xử lý và người chịu trách nhiệm:
Kết quả thử lại:
~~~

Không gọi “chưa quan sát” là “không có”. Phân biệt dữ liệu không tồn tại, không thuộc phạm vi chọn và không được xem vì quyền.

## 14. Những cách đọc sai cần tránh

| Cách đọc sai | Cách làm có căn cứ |
|---|---|
| Payroll result đúng thì FI tự đúng | Kiểm posting run, mapping, account assignment và accounting doc |
| FI cân thì cost center đúng | So từng dòng/partial period và nguồn |
| BK-07 8.700.000 là tổng chi phí | Nối ADV/OFF để giải thích số phải trả sau cấn trừ |
| RET-07 tháng 8 thuộc B vì hiện tại ở B | Dùng ngày gốc 14/07 thuộc A |
| Posting document là accounting document | Phân biệt lớp tổng hợp và lớp FI/CO ghi sổ |
| Tổng theo kỳ và theo tháng làm việc cộng với nhau | Đây là hai cách nhóm cùng phạm vi |
| Gửi lại tạo chứng từ mới để “chắc chắn” | Kiểm result/run đã có và xử lý idempotent |
| Cấp quyền admin để truy nhanh | Dùng trace có kiểm soát và bảo vệ dữ liệu cá nhân |
| Tổng đúng bù được phân bổ sai | Trách nhiệm cost center vẫn là lỗi cần xử lý |
| Một số run thành công là đủ | Kiểm completeness, lỗi một phần và result bị bỏ qua |

Mục tiêu của bài là làm cho mỗi số tiền có thể giải thích được từ **người nào, ngày nào, kết quả nào, quy tắc cost assignment nào, posting run nào và chứng từ nào**. Với HR-07, người học phải giữ được cả hai sự thật: tổng chi phí đầu tiên là 9.700.000 theo L-07, và khoản hồi tố 150.000 ghi trong tháng 8 vẫn thuộc CC-A của ngày 14/07.
