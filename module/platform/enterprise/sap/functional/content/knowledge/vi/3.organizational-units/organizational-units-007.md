# Kiểm tra tiền tệ, lịch, kỳ tài chính và hiệu lực của cấu trúc tổ chức

## 1. Cấu trúc có mã đúng vẫn có thể chưa dùng được

Một company code, plant hoặc sales organization đã tồn tại không có nghĩa mọi giao dịch tại đơn vị đó đều sẵn sàng. Hệ thống có thể thiếu tỷ giá cho ngày cần dùng, lịch làm việc hết phạm vi, kỳ tài chính được xác định khác kỳ người dùng dự kiến hoặc đối tượng nhận chi phí chưa có hiệu lực.

Các lỗi này dễ bị gọi chung là “sai cấu trúc tổ chức”, nhưng cần được tách thành những lớp kiểm tra riêng. Nếu sửa nhầm lớp, functional có thể làm giao dịch đi qua mà vẫn ghi nhận sai kỳ, sai giá trị hoặc sai đối tượng.

Trong **SAP_FUNCTIONAL**, việc kiểm tra phải phục vụ quy trình tài chính, kiểm soát chi phí, mua hàng, bán hàng, sản xuất và logistics. Một ngày giao hàng có thể phụ thuộc lịch; một ngày ghi nhận quyết định năm và kỳ; một số tiền có thể được lưu bằng nhiều tiền tệ; một đối tượng chi phí có thể chỉ hợp lệ trong một khoảng thời gian.

Sau bài này, người học có thể:

- Xác định tiền tệ cần kiểm tra và điều kiện quy đổi.
- Phân biệt lịch làm việc với lịch tài chính và kiểm soát mở kỳ.
- Kiểm chứng ngày ghi nhận ở ranh tháng, ranh năm và ranh hiệu lực.
- Phân biệt đối tượng có hiệu lực theo thời gian với quan hệ tổ chức không vận hành theo cơ chế đó.
- Lập bộ bằng chứng để giải thích sai lệch xuyên phân hệ.

## 2. Lập bản đồ bốn lớp kiểm tra

| Lớp | Câu hỏi trung tâm | Ví dụ sai lệch |
|---|---|---|
| Tiền tệ | Đang xem số tiền bằng tiền nào, quy đổi theo quy tắc và ngày nào? | So 1.000 USD với 25.100.000 VND rồi kết luận FI và CO không khớp |
| Lịch nghiệp vụ | Ngày nào được tính là ngày làm việc của đúng đối tượng? | Kế hoạch bị đẩy sang ngày khác do ngày nghỉ hoặc lịch hết phạm vi |
| Năm và kỳ tài chính | Ngày ghi nhận thuộc năm/kỳ nào, và kỳ đó có được phép ghi nhận không? | Tháng 1 dương lịch lại là kỳ 10 của năm tài chính trước |
| Hiệu lực và sẵn sàng | Đối tượng, thuộc tính hoặc quan hệ có phù hợp tại ngày cần dùng không? | Trung tâm chi phí bắt đầu hiệu lực sau ngày giao dịch |

Một ca giao dịch có thể phải vượt qua cả bốn lớp. Việc một lớp đạt không làm các lớp còn lại tự đạt. Ví dụ, kỳ đã mở không cung cấp tỷ giá còn thiếu; lịch đánh dấu ngày làm việc không tự mở kỳ kế toán.

## 3. Kiểm tra tiền tệ theo ý nghĩa và phạm vi tổ chức

### 3.1. Những loại tiền tệ cần phân biệt

| Khái niệm | Ý nghĩa cần xác định trong dự án |
|---|---|
| Tiền tệ chứng từ hoặc giao dịch | Tiền tệ của số tiền nghiệp vụ đang ghi nhận |
| Tiền tệ company code | Tiền tệ được thiết lập cho phạm vi kế toán của company code |
| Tiền tệ nhóm hoặc tiền tệ song song | Tiền tệ bổ sung được sử dụng theo thiết kế ledger và báo cáo |
| Tiền tệ controlling area | Tiền tệ dùng trong phạm vi kiểm soát chi phí theo cấu hình |
| Tiền tệ đối tượng hoặc báo cáo | Tiền tệ được đối tượng hoặc báo cáo sử dụng trong ngữ cảnh cụ thể |

Không mặc định tất cả đều giống nhau. Cũng không suy rằng mỗi loại luôn được xác định bằng một trường duy nhất ở cùng một màn hình trên mọi edition và release. Cần đọc thiết kế tiền tệ và cấu hình áp dụng cho ledger, company code và phạm vi CO đang xét.

Một controlling area có thể bao gồm các company code dùng tiền tệ khác nhau trong mô hình được hỗ trợ. Khả năng này phụ thuộc lựa chọn và loại tiền tệ của controlling area; không thể kết luận chỉ từ tên đơn vị. [SAP Learning — Organizational Units in Cost Center Accounting](https://learning.sap.com/courses/configuring-cost-center-accounting/describing-the-organizational-units-on-which-cost-center-accounting-is-based_c2f992a3-b04f-4bf0-ad28-55c5fa7fdc3b).

### 3.2. Đọc đúng tỷ giá

Khi có quy đổi, cần kiểm tra:

- Tiền nguồn và tiền đích.
- Loại tỷ giá được dùng.
- Ngày quy đổi thực tế và khoảng hiệu lực của dữ liệu tỷ giá.
- Cách niêm yết trực tiếp hoặc gián tiếp, cùng tỷ lệ chuyển đổi nếu có.
- Giá trị do hệ thống xác định hay được nhập hoặc cố định tại chứng từ.
- Quy tắc làm tròn và số chữ số thập phân liên quan.

Không chỉ đọc một con số trong bảng tỷ giá. Một giá trị niêm yết theo tỷ lệ 100 đơn vị không thể được sử dụng như tỷ lệ cho 1 đơn vị nếu chưa chuyển đúng ngữ nghĩa.

Ngày chứng từ, ngày ghi nhận và ngày quy đổi có thể khác nhau. Trong xử lý FI, SAP mô tả khả năng dùng tỷ giá theo ngày và thay ngày quy đổi theo điều kiện nghiệp vụ. Vì vậy, cần kiểm tra giá trị thực tế trên chứng từ, không mặc định ngày hóa đơn luôn là ngày dùng để quy đổi. [SAP Help — Translating Foreign Currency](https://help.sap.com/docs/SAP_ERP_SPV/34e83d3c59844048bb8289f00ce23ddd/9d4ad953189a424de10000000a174cb4.html).

### 3.3. Ví dụ quy đổi độc lập

Giả định số tiền là 1.000 USD; dự án học tập quy định dùng tỷ giá 1 USD = 25.100 VND cho ngày quy đổi của ca. Bỏ qua mọi khoản thuế, phí và chênh lệch khác.

```text
1.000 USD × 25.100 VND/USD = 25.100.000 VND
```

Hai giá trị có thể cùng mô tả một giao dịch. Để đối chiếu FI và CO, phải chọn cùng loại tiền tệ hoặc áp dụng đúng quy tắc quy đổi, đồng thời cùng đối tượng, kỳ và tập chứng từ.

Nếu một báo cáo hiển thị 25.000.000 VND, chênh 100.000 VND có thể gợi ý ngày hoặc tỷ giá khác, nhưng đó mới là hướng điều tra. Cần kiểm tra chứng từ và quy tắc thực tế trước khi kết luận.

### 3.4. Khi kiểm tra cấu trúc tiền tệ

Ghi rõ company code, ledger và controlling area liên quan; xác nhận các quan hệ gán và điều kiện tương thích của mô hình. Không sửa tiền tệ tổ chức đã có giao dịch như một thao tác thử để làm báo cáo khớp.

Nếu phát hiện thiết kế tiền tệ không phù hợp, cần đánh giá tác động với nhóm tài chính, kiểm soát chi phí và kiến trúc. Một thay đổi tiền tệ nền tảng có thể là thay đổi lớn, không thuộc phạm vi sửa dữ liệu của một ca thực hành đơn lẻ.

## 4. Kiểm tra lịch làm việc và phạm vi ngày

### 4.1. Lịch ngày nghỉ và lịch làm việc có vai trò khác nhau

Lịch ngày nghỉ, hay holiday calendar, biểu diễn các ngày nghỉ được xác định. Lịch nhà máy, hay factory calendar, xác định các ngày làm việc theo quy tắc và phạm vi áp dụng. Khi kiểm tra cần biết lịch nào đang được đối tượng sử dụng, không chỉ lịch nào có tên giống địa điểm.

Một lịch có mã không chứng minh nó bao phủ mọi năm tương lai. Cần đọc thời gian hiệu lực, ngày trong tuần, ngày nghỉ và ngoại lệ làm việc. Đặc biệt kiểm tra khoảng thời gian xa nhất mà hoạch định hoặc lập lịch có thể chạm tới, không chỉ ngày hôm nay.

### 4.2. Gán lịch đúng đối tượng

Plant có thể sử dụng lịch phục vụ các tính toán liên quan. Work center, điểm xuất hoặc các đối tượng khác có thể có thông tin lịch hoặc khả dụng riêng theo quy trình.

Không lấy lịch plant để suy mọi phép tính thời gian đều dùng cùng lịch đó. Chẳng hạn, khi đánh giá năng lực, cần xem lịch và ca của work center có phù hợp không. SAP có ví dụ số ngày làm việc được xác định từ năng lực sẵn có tại work center và cần nhất quán với định nghĩa ca. [SAP Help — Working Days and Work Center Capacity](https://help.sap.com/docs/PRODUCT_ID/1f7c472c02c64a5fb0958c12d80cc0c2/8821ac70b45e426abeac80e6b639537e.html).

### 4.3. Kiểm tra đơn vị thời gian và cách đếm

Một thời gian “2 ngày” cần được làm rõ:

- Hai ngày dương lịch hay hai ngày làm việc?
- Có tính ngày bắt đầu không?
- Lập lịch tiến hay lùi?
- Dùng lịch của đối tượng nào?
- Có thêm thời gian xử lý, thời gian vận chuyển hoặc quy tắc cắt giờ không?
- Với thời điểm trong ngày, múi giờ nào được áp dụng?

Nếu chưa thống nhất các điều này, hai người có thể tính ra hai ngày khác nhau mà chưa ai dùng sai dữ liệu.

### 4.4. Lịch không đồng nghĩa quyền ghi nhận kế toán

Một ngày nghỉ có thể làm thay đổi ngày kế hoạch trong một quy trình, nhưng không phải vì vậy mọi bút toán vào ngày đó đều bị cấm. Ngược lại, ngày làm việc có thể thuộc kỳ đã đóng.

Functional cần xác định cơ chế thực tế đang kiểm tra ngày: lập lịch logistics, năng lực sản xuất, ngày có hiệu lực của dữ liệu hay kiểm soát kỳ kế toán. Không sửa lịch để giải quyết một lỗi mở kỳ.

## 5. Phân biệt fiscal year variant và posting period variant

### 5.1. Fiscal year variant xác định năm và kỳ

**Fiscal year variant**, hay biến thể năm tài chính, xác định cấu trúc kỳ và cách ánh xạ ngày ghi nhận vào năm tài chính. Năm tài chính có thể trùng năm dương lịch hoặc không.

Một cấu trúc theo tháng 4 đến tháng 3 cần xác định rõ năm được gọi theo năm bắt đầu hay năm kết thúc. Không thể suy số năm tài chính chỉ từ tên “tháng 4–3”. Quy tắc year shift và định nghĩa kỳ quyết định kết quả trên hệ thống. [SAP Help — Fiscal Year and Calendar Year](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/3cb1182b4a184bdd93f8d62e3f1f0741/1952d7531a4d424de10000000a174cb4.html?version=2023.latest).

Với biến thể phụ thuộc năm, cần kiểm tra nội dung cho đúng năm và các năm cần sử dụng. Với mô hình có ledger dùng biến thể khác, phải kiểm tra đúng phạm vi ledger/company code được hỗ trợ, thay vì chỉ nhìn một giá trị mặc định.

### 5.2. Posting period variant kiểm soát mở và đóng

**Posting period variant**, hay biến thể kỳ ghi nhận, được dùng để quản lý các khoảng kỳ mở hoặc đóng theo thiết kế. Fiscal year variant không tự cho biết kỳ có được phép ghi nhận hay không. [SAP Learning — Defining Posting Periods](https://learning.sap.com/courses/customizing-financial-document-control/defining-posting-periods-in-financial-accounting).

Có thể kiểm soát khác nhau theo loại tài khoản và phạm vi được cung cấp. Vì vậy, một người dùng ghi được bút toán sổ cái không tự chứng minh hóa đơn khách hàng hoặc nhà cung cấp cũng được ghi trong cùng kỳ.

Khi nhiều đơn vị dùng chung một posting period variant, thay đổi có thể ảnh hưởng nhiều phạm vi. Cần xác định những company code hoặc ledger liên quan trước khi mở hoặc đóng kỳ, theo mô hình của hệ thống.

### 5.3. Kỳ đặc biệt không phải tháng bổ sung

Kỳ đặc biệt được dùng cho mục đích điều chỉnh cuối năm trong mô hình có hỗ trợ. Không coi kỳ 13 là tháng 13 hoặc tự động là tháng 1 của năm sau.

SAP nêu khi ghi vào kỳ đặc biệt, ngày ghi nhận phải thuộc kỳ thường cuối cùng và cần chỉ định kỳ đặc biệt theo chức năng áp dụng. [SAP Learning — Opening and Closing Periods](https://learning.sap.com/courses/local-close-for-the-general-ledger/using-posting-period-variants-to-control-the-opening-and-closing-of-posting-periods_e7818699-66ac-451f-8687-981376d9b6aa).

### 5.4. FI mở chưa chứng minh toàn bộ quy trình mở

Một nghiệp vụ logistics có thể chịu các kiểm soát kỳ hoặc trạng thái ở thành phần liên quan ngoài FI. Đối tượng CO hoặc nghiệp vụ khác cũng có thể có các điều kiện riêng trong phạm vi áp dụng.

Khi một lần nhận hàng hoặc ghi nhận sản xuất bị từ chối, cần đọc lỗi cụ thể và kiểm tra thành phần liên quan. Không kết luận “đã mở kỳ FI nên chắc là lỗi chương trình”. Cũng không mở thêm kỳ một cách tùy ý để thử cho đến khi giao dịch qua được.

## 6. Kiểm tra hiệu lực mà không gán một cơ chế cho mọi đối tượng

### 6.1. Có đối tượng phụ thuộc thời gian, có đối tượng không

Một số dữ liệu hoặc quan hệ có khoảng hiệu lực; một số đơn vị tổ chức kế toán không được quản lý theo cơ chế ngày bắt đầu/ngày kết thúc giống dữ liệu chủ CO.

SAP lưu ý tính phụ thuộc thời gian của enterprise organization không được áp dụng đồng nhất cho mọi thành phần, và nêu company code, controlling area trong kế toán là ví dụ không phụ thuộc thời gian theo cơ chế đó. [SAP Help — Time-Dependency of Enterprise Organizations](https://help.sap.com/docs/SAP_S4HANA_ON-PREMISE/5e23dc8fe9be4fd496f8ab556667ea05/5739145248d10d7de10000000a441470-208.html).

Do đó, “kiểm tra hiệu lực cấu trúc” cần được hiểu rộng nhưng chính xác:

- Nếu đối tượng có thời gian hiệu lực, kiểm tra ngày và phiên bản đúng.
- Nếu quan hệ không có cơ chế đó, kiểm tra trạng thái thiết lập, gán, triển khai và điều kiện sử dụng thực tế.
- Nếu có thay đổi tổ chức, dùng quy trình thay đổi được hỗ trợ, không giả lập bằng cách sửa ngày trên một đối tượng khác.

### 6.2. Cost center là ví dụ dữ liệu có khoảng hiệu lực

Cost center có các khoảng hiệu lực và những thuộc tính có thể thay đổi theo thời gian. Cần kiểm tra đối tượng có hợp lệ tại ngày dùng trong nghiệp vụ, đúng controlling area, company code và các thuộc tính liên quan.

SAP mô tả việc tạo khoảng hiệu lực mới để giữ lịch sử thuộc tính theo thời gian; không phải mọi trường đều có cùng cách thay đổi. [SAP Learning — Creating and Managing Cost Centers](https://learning.sap.com/courses/explaining-cost-center-accounting/creating-and-managing-cost-centers_e1a4e69a-1c6d-4d4d-a7f6-0c2a869be8b1).

Nếu ngày hiện tại là tháng 1 nhưng chứng từ ghi nhận về tháng 12, phải kiểm tra ngữ cảnh ngày mà nghiệp vụ sử dụng. Việc đối tượng hợp lệ hôm nay chưa đủ chứng minh hợp lệ cho giao dịch trước đó.

### 6.3. Hiệu lực khác trạng thái khóa hoặc triển khai

Một đối tượng còn trong khoảng hiệu lực vẫn có thể bị khóa với một loại giao dịch. Một quan hệ đã nhập trong môi trường cấu hình có thể chưa có tại môi trường kiểm thử. Một báo cáo có thể đang dùng ngày khóa hoặc cách lấy mô tả khác với ngày ghi nhận.

Cần ghi rõ đang kiểm tra điều kiện nào. Không kéo dài hiệu lực đến ngày rất xa chỉ để làm mất lỗi khi chưa biết quy tắc cần đáp ứng.

## 7. Quy trình kiểm tra có thể lặp lại

### Bước 1: Chốt ngữ cảnh giao dịch

Ghi sản phẩm, edition, release, môi trường, company code, plant, controlling area, ledger và đối tượng liên quan theo phạm vi. Thu thập loại nghiệp vụ và toàn bộ thông báo nếu đang xử lý lỗi.

### Bước 2: Liệt kê các ngày có ý nghĩa

| Loại ngày | Cần kiểm tra gì? |
|---|---|
| Ngày chứng từ | Phản ánh ngày trên chứng từ nguồn nào? |
| Ngày ghi nhận | Dùng xác định năm/kỳ nào theo quy tắc? |
| Ngày quy đổi | Tỷ giá nào được lựa chọn? |
| Ngày kế hoạch | Tính theo lịch và thời gian nào? |
| Ngày hiệu lực hoặc ngày khóa | Dùng để đọc đối tượng, thuộc tính hoặc cấu trúc nào? |
| Ngày hoặc thời điểm hệ thống | Có vai trò gì trong mặc định, log hoặc tích hợp? |

Không gom các ngày này thành một trường “ngày giao dịch” nếu chúng có thể khác nhau.

### Bước 3: Kiểm tra từng lớp độc lập

Đầu tiên đọc tiền tệ và tỷ giá; sau đó kiểm tra lịch và khoảng ngày; ánh xạ năm/kỳ và trạng thái mở; cuối cùng đối chiếu hiệu lực, khóa và trạng thái triển khai của các đối tượng. Có thể thay thứ tự theo lỗi cụ thể, nhưng không bỏ lớp cần thiết chỉ vì đã tìm được một lỗi.

### Bước 4: Chạy ca biên trên môi trường phù hợp

Ca biên nên bao gồm trước và sau một ngày đổi kỳ, trước và sau ngày hiệu lực, ngày nghỉ và ngày làm việc, ngày có tỷ giá mới, năm kế hoạch tiếp theo. Dùng dữ liệu thử nghiệm đã được cấp, không thay đổi lịch hoặc kỳ dùng chung để tạo lỗi trên hệ thống đang vận hành.

### Bước 5: Đối chiếu bằng chứng và kết luận

Lưu đầu vào, kết quả kỳ vọng, dữ liệu thực tế và tham chiếu chứng từ. Phân biệt nguyên nhân đã xác nhận với giả thuyết. Nếu cần sửa, xác định chủ sở hữu: tài chính, CO, kế hoạch, logistics, dữ liệu hoặc vận hành theo từng phần.

## 8. Tình huống xuyên năm: bốn điều kiện cần cùng đúng

### 8.1. Dữ kiện giả định

Doanh nghiệp học tập có company code C100, tiền tệ company code là VND. Năm tài chính bắt đầu ngày 1 tháng 4 và kết thúc ngày 31 tháng 3; **quy ước đặt tên theo năm bắt đầu**. Có 12 kỳ thường theo tháng, tháng 4 là kỳ 1.

Các dữ kiện bổ sung:

- Cost center CC-A bắt đầu hiệu lực ngày 2027-01-01; dữ liệu và trạng thái cho nghiệp vụ mẫu hợp lệ từ ngày đó.
- Hóa đơn dịch vụ là 1.000 USD, ngày chứng từ 2026-12-31.
- Ngày ghi nhận và ngày quy đổi được thiết kế cho ca là 2027-01-05.
- Tỷ giá học tập ngày 2026-12-31 là 25.000 VND/USD; ngày 2027-01-05 là 25.100 VND/USD. Đây là số giả định, không phải tỷ giá thị trường.
- Bài bỏ qua thuế, phí, chiết khấu và các bút toán khác.
- Phạm vi FI cần cho hóa đơn có kỳ 10 của năm tài chính 2026 được mở theo dữ kiện kiểm thử; các quyền và điều kiện còn lại của ca đã sẵn sàng.

Một phép tính kế hoạch riêng dùng lịch làm việc thứ Hai đến thứ Sáu, nghỉ thứ Bảy và Chủ nhật. Ngày 2027-01-01 được quy định là ngày nghỉ trong **lịch giả định của bài**; không có ngoại lệ khác. Phép tính bắt đầu từ 2026-12-31, cộng hai ngày làm việc, không tính ngày bắt đầu. Lịch phải bao phủ sang năm 2027.

Phép tính lịch và ngày ghi nhận hóa đơn là hai kiểm tra độc lập. Bài chọn cùng ngày kết quả để dễ quan sát, không khẳng định lịch nhà máy tự quyết định ngày hạch toán FI.

### 8.2. Kết quả về tiền tệ

```text
Giá trị chứng từ = 1.000 USD
Giá trị VND theo ngày quy đổi được giao = 1.000 × 25.100
                                        = 25.100.000 VND
```

Nếu nhầm dùng tỷ giá ngày chứng từ, kết quả là 25.000.000 VND, thấp hơn 100.000 VND. Khi đối chiếu, cần xác nhận ngày và tỷ giá thực tế trên chứng từ, không chỉ nhìn ngày hóa đơn.

Theo giả định hóa đơn dịch vụ vào chi phí, bút toán khái quát có Nợ chi phí với CC-A và Có phải trả nhà cung cấp, cùng giá trị 1.000 USD và giá trị quy đổi 25.100.000 VND trong ngữ cảnh tương ứng. Tài khoản, cách thể hiện tiền tệ và các điều kiện cụ thể phải theo hệ thống của bài; đây không phải hướng dẫn áp mã tài khoản bắt buộc.

### 8.3. Kết quả về năm và kỳ

| Ngày ghi nhận | Kỳ thường theo dữ kiện | Năm tài chính |
|---|---:|---:|
| 2026-12-31 | 9 | 2026 |
| 2027-01-05 | 10 | 2026 |
| 2027-03-31 | 12 | 2026 |
| 2027-04-01 | 1 | 2027 |

Ngày 2027-01-05 có năm dương lịch 2027 nhưng thuộc năm tài chính 2026 theo quy ước của bài. Không nhập kỳ 1 chỉ vì đó là tháng 1.

Việc kỳ 10 tồn tại khác với việc kỳ đó được mở. Cần kiểm tra phạm vi tài khoản và các điều kiện của hóa đơn; bảng ánh xạ ngày không tự cho phép ghi nhận.

### 8.4. Kết quả về lịch

- 2026-12-31 là ngày bắt đầu, không đếm vào hai ngày cần cộng.
- 2027-01-01 là ngày nghỉ theo dữ kiện bài.
- 2027-01-02 và 2027-01-03 là cuối tuần.
- 2027-01-04 là ngày làm việc thứ nhất.
- 2027-01-05 là ngày làm việc thứ hai.

Nếu lịch mới chỉ có phạm vi đến 2026-12-31, chưa đủ điều kiện xác minh phép tính này. Cần hoàn tất dữ liệu lịch theo cách được quản lý, sau đó kiểm tra lại. Không dùng giả định “sang năm vẫn giống năm nay” làm bằng chứng hệ thống đã có dữ liệu.

### 8.5. Kết quả về hiệu lực

CC-A hợp lệ cho ngày 2027-01-05 theo dữ kiện. Nếu đổi ngày ghi nhận về 2026-12-31 để dùng kỳ cũ hoặc tỷ giá cũ, sẽ tạo một ca khác và cần kiểm tra điều kiện của CC-A tại ngày đó.

Không kéo lùi ngày bắt đầu hiệu lực chỉ để ca đi qua. Trước hết cần xác nhận ngày nghiệp vụ đúng và chủ dữ liệu chấp nhận thay đổi nào. Thay ngày ghi nhận cũng có thể đổi kỳ, tỷ giá và cách đối chiếu; đó không phải thao tác trình bày.

## 9. Bộ kiểm thử biên cho tình huống

Mỗi ca dưới đây cần được chuẩn bị độc lập; không cộng dồn các hóa đơn thử thành một kết quả của ca chuẩn.

| Ca | Điều kiện thử | Kết quả cần kiểm tra |
|---|---|---|
| TC-01 | Ngày ghi nhận và quy đổi 2027-01-05, CC-A hợp lệ, kỳ phù hợp mở | Kỳ 10/FY2026 và 25.100.000 VND theo dữ kiện |
| TC-02 | Tra ánh xạ ngày 2027-04-01 | Kỳ 1/FY2027 theo biến thể được thiết kế |
| TC-03 | Dùng CC-A tại ngày trước hiệu lực trong ca được chuẩn bị | Nhận diện điều kiện hiệu lực; không ghi nhận sai đối tượng |
| TC-04 | Phạm vi tài khoản cần dùng chưa mở kỳ | Bị kiểm soát theo quy tắc; lỗi được giao đúng nhóm |
| TC-05 | Thiếu tỷ giá cần thiết cho ca ngoại tệ | Nhận diện thiếu dữ liệu quy đổi; không âm thầm dùng số giả định |
| TC-06 | Cộng hai ngày làm việc từ 2026-12-31 | Kết quả 2027-01-05 với lịch và cách đếm đã giao |
| TC-07 | Lịch chưa bao phủ ngày kết quả | Phát hiện thiếu phạm vi trước khi chấp nhận kế hoạch |
| TC-08 | Xem báo cáo ở hai loại tiền tệ | Giải thích được số tiền theo từng ngữ cảnh, so cùng tiền khi đối chiếu |

Để kiểm thử ca thiếu hoặc khóa, dùng bộ dữ liệu hoặc trạng thái được người phụ trách chuẩn bị. Không đóng kỳ đang dùng hoặc xóa tỷ giá chung chỉ để làm ca âm.

## 10. Chẩn đoán sai lệch theo bằng chứng

| Hiện tượng | Kiểm tra trước | Tránh kết luận vội |
|---|---|---|
| Số tiền FI và CO khác | Loại tiền, quy tắc quy đổi, đối tượng, kỳ và tập chứng từ | Không so số thuần mà bỏ tiền tệ |
| Ngày kế hoạch bị đẩy qua cuối tuần | Lịch thực tế, thời gian tính theo ngày nào, hướng lập lịch và ngoại lệ | Không tự sửa ngày kết quả để khớp tính tay |
| Ngày hợp lệ nhưng không ghi nhận được | Năm/kỳ, mở kỳ theo phạm vi, quyền và trạng thái liên quan | Không coi ngày làm việc là bằng chứng kỳ đã mở |
| Tháng 1 hiển thị năm tài chính trước | Biến thể, cách đặt tên và year shift | Không quy lỗi chỉ từ năm dương lịch |
| Cost center có mã nhưng bị từ chối | Hiệu lực, khóa, controlling area, company code và ngày nghiệp vụ | Không tạo mã khác trước khi hiểu nguyên nhân |
| Báo cáo có mã đúng nhưng tên khác | Ngày khóa, cách lấy mô tả và khoảng hiệu lực | Không sửa tên hiện tại để cố thay kết quả lịch sử |
| Cấu hình đúng ở môi trường nguồn nhưng ca đích sai | Trạng thái chuyển, dữ liệu phụ thuộc và giá trị tại đích | Không mặc định mọi thiết lập đã đi cùng gói |

Khi xác định lỗi, lưu dữ kiện cần thiết và nêu rõ lớp đã kiểm tra. Một báo cáo “đã xem cấu hình, không có gì sai” không đủ nếu chưa ghi ngày, tiền tệ và phạm vi đối chiếu.

## 11. Hồ sơ kiểm tra và trách nhiệm xác nhận

```text
Mã yêu cầu hoặc ca kiểm thử:
Môi trường, edition và release:
Company code, ledger, plant, controlling area liên quan:
Ngày chứng từ:
Ngày ghi nhận:
Ngày quy đổi và loại tỷ giá:
Ngày kế hoạch, lịch sử dụng và cách đếm:
Tiền tệ nguồn, đích và số tiền mong đợi:
Fiscal year variant, năm và kỳ xác định:
Posting period variant và phạm vi được mở:
Đối tượng hoặc thuộc tính có hiệu lực theo thời gian:
Trạng thái khóa, triển khai và phụ thuộc khác:
Kết quả thực tế, chứng từ và bằng chứng:
Sai lệch, nguyên nhân đã xác nhận và việc còn mở:
Người xác nhận từng phạm vi:
```

Nhóm tài chính xác nhận năm/kỳ, tiền tệ và quy tắc kế toán trong thẩm quyền. CO xác nhận đối tượng và yêu cầu quản trị chi phí. Kế hoạch, sản xuất hoặc logistics xác nhận lịch và cách tính thời gian. Chủ dữ liệu xác nhận hiệu lực và thuộc tính; nhóm vận hành hỗ trợ môi trường và chuyển thay đổi theo phân công.

Functional nối các kết quả này thành một ca đầu cuối. Không để mỗi nhóm chỉ xác nhận một màn hình mà thiếu người đối chiếu kết quả chung.

## 12. Bài tập tự kiểm tra

### Đề bài

Giữ dữ kiện ở mục 8. Một học viên báo cáo:

- Hóa đơn ngày 2026-12-31 nên chắc chắn phải ghi vào kỳ 12/FY2026.
- Ngày 2027-01-05 là ngày làm việc nên không cần kiểm tra mở kỳ.
- CC-A hợp lệ hôm nay nên có thể dùng cho mọi ngày trước đó.
- Giá trị quy đổi là 25.000.000 VND vì đó là tỷ giá ngày chứng từ.
- Đã có mã lịch nên không cần kiểm tra lịch có bao phủ 2027 không.

Hãy sửa từng nhận định, tính kết quả đúng của ca chuẩn và đề xuất ít nhất ba bằng chứng cần giữ.

### Gợi ý tự đối chiếu

**Năm/kỳ:** Ca chuẩn có ngày ghi nhận 2027-01-05, thuộc kỳ 10/FY2026 theo năm tài chính tháng 4–3 được đặt tên theo năm bắt đầu. Ngày chứng từ không tự quyết định kỳ. Ngay cả 2026-12-31 cũng là kỳ 9 theo dữ kiện, không phải kỳ 12.

**Mở kỳ:** Ngày làm việc và quyền ghi nhận là hai lớp khác nhau. Phải kiểm tra kỳ và phạm vi tài khoản hoặc điều kiện áp dụng cho hóa đơn.

**Hiệu lực:** CC-A bắt đầu từ 2027-01-01. Không suy hợp lệ cho ngày trước đó chỉ vì đang dùng được tại ngày hiện tại. Cần kiểm tra ngày nghiệp vụ và quy tắc của đối tượng.

**Quy đổi:** Ca chuẩn chỉ định ngày quy đổi 2027-01-05 với tỷ giá giả định 25.100 VND/USD. Kết quả là 25.100.000 VND. Cần đối chiếu ngày, loại tỷ giá và giá trị thực tế trên chứng từ.

**Lịch:** Mã lịch chưa chứng minh có đủ nội dung ngày. Phép tính phải đi qua đầu năm 2027 nên cần kiểm tra phạm vi, ngày nghỉ và ngoại lệ. Kết quả hai ngày làm việc theo bài là 2027-01-05.

**Bằng chứng:** Có thể giữ hồ sơ ánh xạ ngày sang năm/kỳ, trạng thái mở kỳ đúng phạm vi, dữ liệu tỷ giá và ngày quy đổi, khoảng hiệu lực của CC-A, lịch các ngày liên quan, cùng chứng từ kết quả. Bằng chứng cần có môi trường và bộ lọc để người khác tra lại.

## 13. Tiêu chí chấp nhận kết quả kiểm tra

Cấu trúc đủ điều kiện cho phạm vi đã thử khi tiền tệ và quy đổi được giải thích, lịch bao phủ ngày cần sử dụng, ngày ghi nhận được ánh xạ đúng và được phép trong phạm vi phù hợp, còn đối tượng và quan hệ liên quan đã có trạng thái sử dụng đúng.

Kết luận cần ghi giới hạn về quy trình, thời gian và môi trường đã kiểm tra. Một ca đạt hôm nay chưa chứng minh lịch cho năm sau, tỷ giá của ngày khác hoặc đối tượng tại một khoảng hiệu lực khác cũng đã sẵn sàng.
